"""config: LV95 <-> world (local) and WGS84 transforms."""
import numpy as np
import pytest

import config


def test_paths_come_from_the_environment():
    # conftest points them into a temporary folder (there are no personal fallbacks any more)
    assert config.ROOT == __import__("os").environ["MAGLIASO_ROOT"]
    assert config.WORK.startswith(config.ROOT) and config.DATA.startswith(config.ROOT)


def test_origin_is_world_zero():
    assert config.lv95_to_local(config.E0, config.N0) == (0.0, 0.0)
    assert config.local_to_lv95(0.0, 0.0) == (config.E0, config.N0)


@pytest.mark.parametrize("x, y", [(0.0, 0.0), (1234.5, -987.25), (-7230.0, -4731.0), (5000.0, 7000.0)])
def test_local_lv95_round_trip(x, y):
    e, n = config.local_to_lv95(x, y)
    x2, y2 = config.lv95_to_local(e, n)
    assert x2 == pytest.approx(x, abs=1e-9) and y2 == pytest.approx(y, abs=1e-9)


def test_axes_east_north_and_true_scale():
    # x = east, y = north; 1 m in the world is K m of LV95 grid (the projection's point scale)
    e0, n0 = config.local_to_lv95(0, 0)
    e1, n1 = config.local_to_lv95(1000, 0)
    e2, n2 = config.local_to_lv95(0, 1000)
    assert e1 - e0 == pytest.approx(1000 * config.K) and n1 == n0
    assert n2 - n0 == pytest.approx(1000 * config.K) and e2 == e0
    assert config.K == pytest.approx(1.000137, abs=1e-5)


def test_wgs_round_trip_and_place():
    lat, lon = config.lv95_to_wgs(config.E0, config.N0)
    # the map origin lies in the Malcantone, between Magliaso and Pura
    assert 45.95 < lat < 46.05 and 8.85 < lon < 8.95
    e, n = config.wgs_to_lv95(lat, lon)
    assert e == pytest.approx(config.E0, abs=0.01) and n == pytest.approx(config.N0, abs=0.01)
    x, y = config.wgs_to_local(lat, lon)
    assert abs(x) < 0.01 and abs(y) < 0.01      # pyproj round trip ~1 mm


def test_wgs_north_is_plus_y():
    lat, lon = config.lv95_to_wgs(config.E0, config.N0)
    x, y = config.wgs_to_local(lat + 0.01, lon)      # ~1.1 km north
    assert 1100 < y < 1120 and abs(x) < 40       # grid convergence ~1 degree
    x, y = config.wgs_to_local(lat, lon + 0.01)      # ~770 m east at 46 deg
    assert 760 < x < 785 and abs(y) < 40


def test_terrain_block_covers_bounds():
    assert config.TER_X1 - config.TER_X0 == pytest.approx((config.TER_SIZE - 1) * config.TER_SQUARE)
    xs = np.array([config.wgs_to_local(lat, lon)[0] for lat, lon in config.BOUNDARY])
    ys = np.array([config.wgs_to_local(lat, lon)[1] for lat, lon in config.BOUNDARY])
    assert xs.min() > config.TER_X0 and xs.max() < config.TER_X1
    assert ys.min() > config.TER_Y0 and ys.max() < config.TER_Y1
