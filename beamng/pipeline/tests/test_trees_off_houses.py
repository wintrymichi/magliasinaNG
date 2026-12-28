"""trees_off_houses.py: trees under a roof and crowns that reach into a house; canopy.py: no trunk is moved into a house."""
import numpy as np
import pytest
import canopy
import trees_off_houses as th

SIZES = canopy.model_sizes()
FAM = th.family(set(SIZES), SIZES)
BIG, NARROW = "tree_oak_large_a", "tree_aspen_forest_a"


def slab(x0, y0, x1, y1, z):
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return np.array([[a, b, c], [a, c, d]], float)


@pytest.fixture(scope="module")
def roofs():
    """A house of 10 x 10 m, 8 m high, and a railing 20 cm wide beside it; the ground at 0."""
    return th.Roofs(np.concatenate([slab(20, 20, 30, 30, 8.0), slab(10, 40, 40, 40.2, 5.0)]), 0.0, 0.0, 60.0)


def put(roofs, name, x, y, h, z=0.0):
    return th.put_right(roofs, SIZES, FAM, name, x, y, z, h / SIZES[name][0])


@pytest.mark.parametrize("h", [6.0, 15.0])
def test_a_tree_in_a_house_goes(roofs, h):
    assert put(roofs, BIG, 25, 25, h) == "out"


def test_what_stays(roofs):
    assert put(roofs, "tree_oak_sml_a", 25, 25, 3.0) is None                 # a potted tree under a canopy
    assert put(roofs, "tree_oak_sml_a", 25, 25, 6.0, z=8.0) is None          # on the roof terrace
    assert put(roofs, "generibush", 20.6, 25, 1.5) is None                   # a shrub under the eaves
    assert put(roofs, BIG, 25, 40.1, 12.0) is None                           # a railing is no roof
    assert put(roofs, BIG, 50, 50, 15.0) is None


def test_a_wide_crown_beside_a_house_gets_narrower(roofs):
    h, r = 16.0, SIZES[BIG][1] * 16.0 / SIZES[BIG][0]
    x = 30 + r / 2
    assert roofs.reach(x, 25, 0.0, "broadleaf", h, r) > th.TOUCH
    got = put(roofs, BIG, x, 25, h)
    if got != "out":
        n, s = got
        assert roofs.reach(x, 25, 0.0, "broadleaf", SIZES[n][0] * s, SIZES[n][1] * s) <= th.TOUCH
        assert th.put_right(roofs, SIZES, FAM, n, x, 25, 0.0, s) is None     # a second run leaves it


def test_a_trunk_is_not_free_inside_a_house():
    house = slab(100, 100, 120, 120, 9.0)                                    # the walls are 10 m from the trunk
    grp = np.full(len(house), canopy.HOUSE, np.int8)
    none = canopy.Bins(np.zeros((0, 3, 3)), np.zeros(0, np.int8))
    T = canopy.TileRasters(0, 0, none, canopy.Bins(house, grp), np.zeros((0, 3)), [])
    assert canopy.SOLID_NAMES[canopy.HOUSE] == "edificio"
    assert T.blocked(110.0, 110.0, 0.0, 15.0) == "edificio" and not T.trunk_free(110.0, 110.0, 0.0, 15.0)
    assert T.blocked(125.0, 110.0, 0.0, 15.0) is None and T.trunk_free(125.0, 110.0, 0.0, 15.0)
