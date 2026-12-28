"""carriageways.measure: the edges of the survey beside a one-way line of swissTLM3D."""
import numpy as np
import shapely

import carriageways as c


def test_measure_finds_the_middle():
    # the line lies on the left edge of a carriageway 8 m wide that lies to the right of it (travel north: x 0..8)
    Q = np.column_stack([np.zeros(31), np.linspace(0, 60, 31), np.zeros(31)])
    left, right = c.measure(Q, 8.0, shapely.box(0, -5, 8, 65))
    assert np.abs(left).max() < 0.3 and np.abs(right - 8).max() < 0.3
    left, right = c.measure(Q, 8.0, shapely.box(0, -5, 40, 65))     # a square: no carriageway to measure
    assert np.isnan(left).all()


def test_a_lower_road_in_the_same_polygon_is_not_the_motorway():
    """The A2 at Maroggia: a lane 4 m under the motorway beside its left edge, one survey polygon for both."""
    y = np.linspace(0, 200, 101)
    classes = {"Autobahn": (12.0, "road"), "4m Strasse": (4.0, "road")}

    def run(dz):
        lines = [({"OBJEKTART": "Autobahn", "RICHTUNGSG": "Wahr"}, np.column_stack([0 * y, y, 0 * y + 310.0])),
                 ({"OBJEKTART": "4m Strasse"}, np.column_stack([0 * y, y, 0 * y + 310.0 - dz]))]
        ends = np.array([[0, 1], [2, 3]])
        pos = np.array([[0.0, 0], [0, 200], [0, 0], [0, 200]])
        out, fits = c.fit(lines, ends, pos, classes, [shapely.box(-2, -5, 14, 205)], [], lambda p: False)
        i = np.argmin(np.abs(out[0][1][:, 1] - 100))
        return out[0][1][i, 0], fits[0][0][i]
    x, w = run(4.0)
    assert abs(x - 8.0) < 0.3 and abs(w - 12.0) < 0.4          # 2..14
    x, w = run(0.5)                                             # at the same height: as before
    assert x < 7.5


def test_a_short_viaduct_much_wider_than_its_lane_is_measured():
    """The A2 at Chiasso Centro: the deck with the exit lane on it is 24 m wide where 11 m are usual, along its whole length."""
    y = np.linspace(0, 60, 31)
    lines = [({"OBJEKTART": "Autobahn", "RICHTUNGSG": "Wahr"}, np.column_stack([0 * y, y, 0 * y + 310.0]))]
    ends, pos, classes = np.array([[0, 1]]), np.array([[0.0, 0], [0, 60]]), {"Autobahn": (11.0, "road")}

    def width(bridge):
        out, fits = c.fit(lines, ends, pos, classes, [shapely.box(-1, -5, 23, 65)], [shapely.box(-1, -5, 23, 65)], lambda p: bridge)
        return float(fits[0][0][len(fits[0][0]) // 2])
    assert abs(width(True) - 24.0) < 0.5 and width(False) < 12.0      # on the ground such a width is a square, not a carriageway
