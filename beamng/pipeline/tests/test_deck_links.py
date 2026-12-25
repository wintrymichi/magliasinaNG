"""network.deck_links: the short lines between two lanes on a viaduct are part of it."""
import numpy as np

import network


def line(points, structure="Keine", cls="Einfahrt"):
    return ({"OBJEKTART": cls, "KUNSTBAUTE": structure}, np.array(points, float))


def test_a_link_in_the_air_is_a_bridge(monkeypatch):
    monkeypatch.setattr(network, "ground_over", lambda Q: 50.0 - float(np.median(Q[:, 2])))
    lines = [line([[0, 0, 60], [0, 100, 55]], "Bruecke"), line([[0, 100, 55], [0, 200, 52]], "Bruecke"),
             line([[4, 100, 55], [4, 200, 56]], "Bruecke"), line([[0, 100, 55], [4, 100, 55]], cls="Verbindung"),
             line([[0, 200, 52], [0, 230, 50]])]
    ends = np.array([[0, 1], [1, 2], [3, 4], [1, 3], [2, 5]])
    assert network.deck_links(lines, ends) == {3: 1}
    assert [p["KUNSTBAUTE"] for p, _ in lines] == ["Bruecke"] * 4 + ["Keine"]


def test_other_short_lines_stay(monkeypatch):
    over = [0.0]
    monkeypatch.setattr(network, "ground_over", lambda Q: over[0])
    ends = np.array([[0, 1], [2, 3], [1, 2]])
    a, b = line([[0, 0, 60], [0, 50, 60]], "Bruecke"), line([[0, 60, 60], [0, 99, 60]], "Bruecke")
    for link, ground in ((line([[0, 50, 60], [0, 60, 60]]), -0.2),                  # the ground between two bridges
                         (line([[0, 50, 60], [0, 60, 62]]), -5.0),                  # not level
                         (line([[0, 50, 60], [0, 60, 60]], cls="1m Weg"), -5.0),
                         (line([[0, 50, 60], [20, 55, 60], [0, 60, 60]]), -5.0)):    # too long
        over[0] = ground
        lines = [a, b, link]
        assert network.deck_links(lines, ends) == {} and lines[2] is link
