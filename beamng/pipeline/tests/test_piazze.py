"""piazze.py: a square on a slope with a house, a road and a bump: what is paved, how high, what stands where."""
import json
import math
import os
import uuid
import xml.etree.ElementTree as ET

import numpy as np
import pytest
import shapely
from shapely.geometry import LineString, Point, box

import cdae
import piazze as pz

HOUSE = box(0, 30, 40, 42)
SQUARE = box(0, 0, 40, 30)


class Ground:
    """A slope of 4 % with a sharp ridge of 12 cm, as the triangles of the terrain have them: 1.5 m squares from a corner of its own."""
    x0, y0, sq, n = -300.1, -300.2, 1.5, 400
    lay = np.zeros((400, 400), np.uint8)

    def at(self, x, y):
        return 200 + 0.04 * np.asarray(x) + 0.12 * np.clip(1 - np.abs(np.asarray(y) - 14.8) / 1.5, 0, 1)


class Level:
    def __init__(self, things=()):
        self.ter, self.extra = Ground(), {}
        self.items, self.tall = np.array(things, float).reshape(-1, 2), np.zeros(len(things), bool)
        self.ai = [(LineString([(5, -20), (5, 60)]), 3.0, 1)]
        self.ai_tree = shapely.STRtree([a[0] for a in self.ai])

    def near(self, b, pad=0.5, keep=None):
        return {k: v for k, v in self.extra.items() if keep is None or keep(k)}


class Osm:
    def __init__(self, **k):
        self.k = {"houses": [(HOUSE, {"building": "yes"})], "ways": [(LineString([(-5, 0), (45, 0)]), {"highway": "residential"})],
                  "points": [(Point(20, 31), {"amenity": "restaurant"})], "other": [], **k}

    def near(self, kind, g):
        return [(a, t) for a, t in self.k[kind] if a.intersects(g)]


def square(lev=None, osm=None, **tags):
    pl = pz.Place(lev or Level(), osm or Osm(), "w1", "Piazza", SQUARE, tags)
    pl.kind = pl.style()
    pl.paved = pl.kind is not None
    if pl.paved:
        pl.level()
    return pl


@pytest.fixture(scope="module")
def done():
    pl = square()
    mesh, under = pz.paved(pl)
    return pl, mesh, under, pz.furnish(pl)


def test_the_paving_covers_the_ground_and_leaves_the_road(done):
    pl, mesh, under, _ = done
    T = np.concatenate(mesh.P)[np.concatenate([t for q in mesh.T.values() for t in q])]
    x, y = (a.ravel() for a in np.meshgrid(np.arange(1, 39, .31), np.arange(5, 29, .31)))
    g = Ground().at(x, y)
    z = pz.heights(np.stack([x, y], 1), T, g, -1, 1)
    assert under < 0.005 and np.isfinite(z).all()
    assert (z - g).min() > 0.002 and (z - g).max() < 0.25                    # over the ridge too, and no step to trip on
    assert T[:, :, 1].min() > 2.0                                            # the carriageway stays


def test_nothing_stands_on_a_lane_in_a_house_or_in_another_thing(done):
    pl, _, _, t = done
    assert len(t.out) > 20 and t.lights
    kinds = {q[0] for q in t.out}
    assert {"prop_piazza_table", "prop_piazza_chair", "prop_piazza_lamp"} <= kinds and any("fountain" in k for k in kinds)
    lane = LineString([(5, -20), (5, 60)]).buffer(1.5)
    for kind, x, y, z, *_ in t.out:
        p = Point(x, y)
        assert SQUARE.contains(p) and not lane.contains(p) and not HOUSE.contains(p), kind
        assert -0.1 < z - Ground().at(x, y) < 0.25, kind
    big = [q for q in t.out if any(k in q[0] for k in ("fountain", "tree_ring", "lamp", "umbrella", "bench", "planter"))]
    for i, a in enumerate(big):
        for b in big[:i]:
            assert math.hypot(a[1] - b[1], a[2] - b[2]) > 0.6, (a, b)


def test_the_same_square_every_time(done):
    pl = square()
    pz.paved(pl)
    assert pz.furnish(pl).out == done[3].out


def test_openstreetmap_says_the_ground():
    assert square(surface="grass").kind is None
    assert square(surface="cobblestone").kind == "acciottolato"
    assert square(surface="paving_stones").kind == "lastre"


def test_a_floor_made_by_hand_is_seen():
    lev = Level()
    c = np.array([(0, 0), (40, 0), (40, 30), (0, 30)], float)
    P = np.c_[c, Ground().at(c[:, 0], c[:, 1]) + 0.13]
    lev.extra = {"props/collegiata": [("mp_x", P[[[0, 1, 2], [0, 2, 3]]])]}
    assert square(lev).hand > 0.9 and square().hand == 0


def test_the_lid_of_a_car_park_is_ground():
    lev = Level()
    c = np.array([(8, 8), (30, 8), (30, 26), (8, 26)], float)
    P = np.c_[c, Ground().at(c[:, 0], 0 * c[:, 1]) + 0.15]
    lev.extra = {"walls": [("mp_wall_stone_top", P[[[0, 1, 2], [0, 2, 3]]])]}
    pl = square(lev)
    assert float(pl.r.ask(pl.floor, (20, 20))[0]) > Ground().at(20, 20) + 0.15 and not pl.taken[44:54, 44:54].any()


def test_the_encoded_paving_reads_back(done):
    data, n = pz.encode_paving(done[1], np.array([20.0, 15.0, 0.0]))
    d = cdae.decode(data)
    a = cdae.mesh_arrays(cdae.finest_meshes(d)[0])
    assert n < 1500 and {m["name"] for m in d["materials"]} <= {f"mp_piazza_{g}" for g in pz.GROUNDS}
    assert np.abs(a["verts"][:, 0]).max() < 21 and a["verts"][:, 2].min() > 199


def test_every_thing_has_its_model_a_radius_and_a_place_in_the_plan(tmp_path):
    z = pz.kit()
    names = sorted({k.split(".")[0] for k in z.files})
    assert set(names) == set(pz.RADIUS)
    plan = json.load(open(os.path.join(pz.DATI, "..", "ticino", "zones", "ticino_plan.json")))["forestTypes"]
    assert {f"prop_piazza_{n}" for n in names} <= set(plan)
    for n in names:
        p = str(tmp_path / f"{n}.dae")
        pz.write_thing(p, z, n)
        t = open(p, encoding="utf-8").read()
        ET.fromstring(t)
        assert t.count('name="Colmesh-1" type="NODE"') == 1 and t.count('id="collision-1"') == 1, n
        for lo, hi in pz.solids(n, z[f"{n}.0.p"]):
            assert all(a < b for a, b in zip(lo, hi)), n


def test_materials_are_the_same_in_every_zone():
    m = pz.materials()
    assert [x["persistentId"] for x in m] == [x["persistentId"] for x in pz.materials()]
    assert all(str(uuid.UUID(x["persistentId"])) == x["persistentId"] for x in m) and all(x["name"].startswith("mp_piazza_") for x in m)


def test_a_level_that_has_it_is_left_alone(tmp_path):
    os.makedirs(os.path.join(tmp_path, "levels", pz.LEVEL_NAME, *pz.D.split("/")))
    assert pz.piazze_step(str(tmp_path)) == 0


def test_a_runway_or_a_wide_path_is_no_square():
    o = pz.Osm.__new__(pz.Osm)
    o.near = Osm().near
    assert o.like_a_square(SQUARE)
    assert not o.like_a_square(box(0, 26, 200, 30)) and not o.like_a_square(box(300, 300, 340, 330))


def flat(x0, y0, x1, y1, z=200.2):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return np.array([[a, b, c], [a, c, d]], float)


class Shapes(list):
    @property
    def shapes(self):
        return self

    def tris(self, s):
        return [("mp_wall_stone_top", s.T)]


class Slab:
    file, group = "a.cdae", "walls"

    def __init__(self, *T):
        self.T = np.concatenate(T)


def test_a_bare_slab_between_roads_is_a_square_a_wall_and_a_court_are_not():
    """Piazza Castello in Lugano and what is like it; not the top of a wall, a court away from the road, a terrace over it."""
    lev = Level()
    lev.ter.at = lambda x, y: np.full(np.shape(x), 200.0)
    lev.ai = [(LineString([(5, -20), (5, 160)]), 6.0, 1), (LineString([(5, -20), (60, -20)]), 6.0, 1)]
    lev.head = lambda s: (s.T.min((0, 1)), s.T.max((0, 1)))
    island, wall, court, terrace = flat(9, -16, 35, 10), flat(9, 20, 9.4, 80), flat(40, 60, 70, 90), flat(9, 100, 35, 126, 203.0)
    lev.ls = Shapes([Slab(island, wall), Slab(court, terrace)])
    core = (-50, -50, 200, 200)
    got = pz.yards(lev, core, shapely.Polygon())
    assert len(got) == 1 and got[0][2].area == pytest.approx(676, rel=0.05) and got[0][3]["yard"]
    lev.extra = {"buildings/citta": [("bld_roof", flat(22, -30, 60, 40, 209.0))]}          # the slab goes on under a house
    p = pz.yards(lev, core, shapely.Polygon())[0][2]
    assert p.bounds[2] < 22 and p.area > 280
    assert pz.yards(lev, core, box(0, -30, 40, 20)) == []                  # a square of OpenStreetMap has it


def test_a_yard_with_heaps_stays_as_it_is_a_square_does_not():
    lev = Level()
    assert not pz.uneven(square(lev, yard=True))
    lev.ter = Ground()
    lev.ter.at = lambda x, y: 200 + 0.8 * np.sin(np.asarray(x) / 2.5)      # the bank of a river
    assert pz.uneven(square(lev, yard=True)) and not pz.uneven(square(lev))


def test_no_paving_over_an_open_ramp():
    lev = Level()
    lev.ter = Ground()
    lev.ter.lay = Ground.lay.copy()
    i, j = int((10 + 300.2) / 1.5), int((25 + 300.1) / 1.5)
    lev.ter.lay[i:i + 4, j:j + 4] = 255
    pl = square(lev)
    assert not pl.free.intersects(Point(27, 12)) and square().free.contains(Point(27, 12))


def test_no_grass_on_a_paving(tmp_path):
    f = tmp_path / "forest" / "edge_tuft_a.forest4.json"
    c = tmp_path / "forest" / "edge_clump_r0_1.forest4.json"
    f.parent.mkdir()
    row = lambda x, r=(1, 0, 0, 0, 1, 0, 0, 0, 1): json.dumps({"pos": [x, 5, 200], "rotationMatrix": r, "scale": 1, "type": "t"}) + "\n"
    f.write_text(row(5) + row(12))
    c.write_text(row(10.8) + row(10.8, (0, 1, 0, -1, 0, 0, 0, 0, 1)))        # along x it reaches the paving, along y not
    assert pz.weed(str(tmp_path), [box(0, 0, 10, 10)]) == 2
    assert [json.loads(q)["pos"][0] for q in f.read_text().splitlines()] == [12] and len(c.read_text().splitlines()) == 1
