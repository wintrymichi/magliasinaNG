"""false_kerbs.py: a wide stone gets narrow without a step; a low wall on the edge of a pavement goes, one beside it stays."""
import false_kerbs as fk
import numpy as np
import shapely
import stone_kerbs as sk


def test_a_wide_stone_gets_narrow_slowly():
    """One stone 0.8 m wide, that parts into two of 0.3 m with a lens of road between them."""
    stone = shapely.Polygon([(0, 0), (30, 0), (30, 0.3), (30, 1.2), (30, 1.5), (18, 1.5), (10, 0.8), (0, 0.8)])
    lens = shapely.Polygon([(12, 0.3), (29.7, 0.3), (29.7, 1.2), (18, 1.2)])
    road = shapely.Polygon([(0, 0.82), (10, 0.82), (18, 1.52), (30, 1.52), (30, 8), (0, 8)])
    left = fk.split(stone.difference(lens), lens, road)
    wide = [left.intersection(shapely.LineString([(x, -1), (x, 3)])).length for x in np.arange(0.5, 29, 0.25)]
    assert min(wide) > 0.2 and wide[0] > 0.75 and max(wide[60:]) < 0.45
    assert np.abs(np.diff(wide)).max() < 0.2


def box(x0, x1, y0, y1, z):
    a, b, c, d = [x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]
    return np.array([[a, b, c], [a, c, d]], float)


class Level:
    def __init__(self, wall):
        one = type("S", (), {"group": sk.GROUP})
        two = type("S", (), {"group": sk.ROADS[0]})
        self.shapes = [one, two]
        self.of = {one: [(sk.WALK, box(0, 20, 0.15, 2, 1.0)), (sk.STONE, box(0, 20, 0, 0.15, 1.0)), (sk.STONE, wall)],
                   two: [("mp_road_asphalt", box(-5, 25, -6, 0.3, 0.9))]}

    def materials(self, s):
        return [m for m, _ in self.of[s]]

    def tris(self, s, keep=lambda m: True):
        return [(m, t) for m, t in self.of[s] if keep(m)]


def test_the_edge_of_a_pavement_is_there_once():
    p, where = fk.doubled(Level(box(4, 14, -0.25, 0.3, 1.08)))
    assert len(where) == 1 and len(p) == 6
    for other in (box(4, 14, -0.9, -0.3, 1.08), box(4, 14, 0.5, 1.0, 1.08), box(4, 14, -0.25, 0.3, 1.25)):          # beside it; on it; a real wall
        assert not fk.doubled(Level(other))[1]
