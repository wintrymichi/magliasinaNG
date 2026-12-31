"""luoghi.py (the castles of Bellinzona) and the data the Ticino zones take from the Malcantone's hand-made houses."""
import json
import os

import numpy as np
import shapely

import luoghi

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "dati")


def square(x0, y0, x1, y1, z):
    a, b, c, d = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    return np.array([[a, b, c], [a, c, d]], float)


def test_malcantone_has_no_places():
    assert luoghi.places() == [] and luoghi.areas() == []


def test_places_file():
    for p in json.load(open(os.path.join(DATI, "luoghi_ticino.json")))["places"]:
        poly = shapely.Polygon(p["poly"])
        assert poly.is_valid and p["kind"] in ("castle", "lugano", "ascona", "bellinzona", "chiasso", "locarno", "morcote", "gandria", "madonna_sasso", "cadenazzo", "melide", "lugano_sud", "aree_a2", "serfontana", "riva", "manno", "mcd_locarno", "muralto", "via_zurigo", "cpt_locarno", "foppa", "diga", "lavertezzo", "gottardo", "ambri", "giornico", "mogno", "foroglio", "brissago", "gurin", "corippo", "sonogno", "airolo", "biasca", "faido", "generoso", "rivera", "tamaro_linea", "mendrisio", "liceo_mendrisio", "mendrisio_centro", "icec", "trevano", "cinestar", "aeroporto", "san_salvatore", "paradiso")
        for k in ("windows", "plain", "false_above"):
            for q in p.get(k, []):
                assert shapely.Polygon(q).is_valid and shapely.Polygon(q).intersects(poly), (p["name"], k)


def test_merlon_is_closed_and_turned_out():
    m = luoghi.MERLON
    t = luoghi.merlon(np.array([5.0, 3.0, 10.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), m["w"], m["d"], m["h"], m["notch"],
                      m["foot"])
    vol = np.einsum("ij,ij->i", t[:, 0] - [5, 3, 10], np.cross(t[:, 1] - [5, 3, 10], t[:, 2] - [5, 3, 10])).sum() / 6
    want = (m["w"] * (m["h"] + m["foot"]) - m["w"] * m["notch"] / 2) * m["d"]
    assert abs(vol - want) < 0.05 * want
    assert abs(t[:, :, 2].max() - 10 - m["h"]) < 1e-9


def test_battlements_round_a_tower_but_not_against_a_higher_one():
    low, high = square(0, 0, 10, 10, 20.0), square(10, 0, 20, 10, 30.0)
    none = shapely.Polygon()
    alone = luoghi.battlements(low, low, none)
    assert len(alone) == 4 * 5 and all(abs(m[:, :, 2].min() - 20 + luoghi.MERLON["foot"]) < 1e-6 for m in alone)
    beside = luoghi.battlements(low, np.concatenate([low, high]), none)
    assert len(beside) < len(alone)
    assert not luoghi.battlements(low, low, shapely.box(-1, -1, 11, 11))


def test_a_slab_over_the_walk_goes():
    wall = np.array([[[0, 0, 0], [10, 0, 0], [10, 0, 5]], [[0, 1, 5], [10, 1, 5], [10, 1, 40]]], float)
    soup = {"bld_plaster": [(wall, np.zeros((2, 3, 2)), np.ones((2, 3, 4)))],
            "bld_roof_flat": [(square(0, 0, 10, 2, 5.0), np.zeros((2, 3, 2)), np.ones((2, 3, 4)))]}
    place = {"name": "x", "poly": [[-1, -1], [11, -1], [11, 3], [-1, 3]]}
    assert luoghi.castle(place, soup)[1].get("false_dropped", 0) == 0
    assert luoghi.castle({**place, "false_above": [place["poly"]]}, soup)[1]["false_dropped"] == 1


def test_ages_of_the_hand_made_houses_are_up_to_date():
    """dati/case_mano_eta.json (python case_auto.py eta) names every hand-made house: a zone has no register entry
    for them, a house missing there would lose its age in the Ticino palette."""
    import case_auto
    now = {}
    case_auto.palette(now)
    assert set(now) == set(json.load(open(case_auto.AGES)))


def wall(x0, y0, x1, y1, z0, z1):
    a, b, c, d = (x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)
    return np.array([[a, b, c], [a, c, d]], float)


def test_the_walls_that_go_on_outside_the_polygon():
    poly = shapely.box(0, -1, 10, 3)
    walls = np.concatenate([
        wall(0, 0, 9, 0, 0, 8), wall(9, 0, 30, 0, 0, 8), wall(9, 1.5, 30, 1.5, 0, 8), wall(30, 0, 30, 1.5, 0, 8),    # one wall
        wall(30, 1.5, 30, 20, 0, 8),                                                      # and on, round a corner
        wall(5, 3.1, 5, 12, 0, 8), wall(5, 12, 15, 12, 0, 8),                             # a house against the castle
        wall(40, 0, 60, 0, 0, 8),                                                         # after a gap
        wall(20, 1.6, 20, 9, 7.8, 8)])                                                    # the rim of a roof
    walls = np.concatenate([walls, wall(5, 0, 5, 3.1, 0, 8)])
    house = np.array([[8.0, 12.0]])                                                       # its window
    g = luoghi.follow(poly, walls, house)
    has = [g.contains(shapely.Point(*p)) for p in ((20, 0), (20, 0.75), (30, 15), (10, 12), (50, 0), (20, 6))]
    assert has == [True, True, True, False, False, False]
    assert luoghi.follow(poly, walls[2:4], house).equals(poly)                            # nothing of the castle there


def test_a_slab_over_a_walk_that_climbs_goes():
    slab = np.array([[[0, 1, 5], [10, 1, 5], [10, 1, 40]]], float)
    walk = np.array([[[0, 0, 3], [10, 0, 6], [10, 2, 6]], [[0, 0, 3], [10, 2, 6], [0, 2, 3]]], float)
    place = {"name": "x", "poly": [[-1, -1], [11, -1], [11, 3], [-1, 3]], "false_above": [[[-1, -1], [11, -1], [11, 3], [-1, 3]]]}
    soup = {"bld_plaster": [(slab, np.zeros((1, 3, 2)), np.ones((1, 3, 4)))],
            "bld_roof_tegole": [(walk, np.zeros((2, 3, 2)), np.ones((2, 3, 4)))]}
    assert luoghi.castle(place, soup)[1]["false_dropped"] == 1


def test_a_house_of_the_malcantone_keeps_its_colour_in_a_zone(monkeypatch):
    """The block beside the Coop of Caslano: pale yellow in v3.5, salmon in ti_0_m1 (2026-12-23)."""
    import area
    import case_auto
    coop, lugano = shapely.box(876, -2030.5, 896, -2010), shapely.box(6300, 1400, 6330, 1430)
    assert not case_auto.is_block(coop)
    want = area.malcantone().area
    monkeypatch.setattr(case_auto, "ZONE", {"name": "ti_0_m1"})
    monkeypatch.setattr(area, "ZONE", {"name": "ti_0_m1"})
    monkeypatch.setattr(area, "_cache", {})
    assert abs(area.malcantone().area - want) < 1 and area.ZONE
    assert not case_auto.is_block(coop) and case_auto.is_block(lugano)
    tone = case_auto.Style(case_auto.palette(), "new", "886.3:-2020.4", block=case_auto.is_block(coop)).tone
    assert tone == (239, 222, 170)


def test_the_period_of_a_house_does_not_hang_on_the_hash_seed():
    import case_auto
    assert case_auto.main_period(["late", "new"]) == case_auto.main_period(["new", "late"]) == "new"
    assert case_auto.main_period(["mid", "old", "mid"]) == "mid" and case_auto.main_period([]) is None
    assert case_auto.main_period(["mid", "old"]) == "old"
