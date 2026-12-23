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
        assert poly.is_valid and p["kind"] in ("castle", "lugano")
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
