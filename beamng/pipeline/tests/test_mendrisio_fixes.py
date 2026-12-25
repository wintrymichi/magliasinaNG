"""The faults of the first build of the zone of Mendrisio (2026-12-23): a path that ran away from its data, the ground
raised over a tunnel laid on the road beside it, a fence
in pieces on its wall, the Malcantone's roadside walls in a zone, a new petrol canopy on a
bank, chains under their real name."""
import types
import numpy as np
import pytest
import shapely
from scipy.spatial import cKDTree

import area
import fences
import fuel_stations
import network_surface
import shopfronts
import tunnels
import walls


# ---------------------------------------------------------------- network_surface: a path under a railway
def _path(profile, zt):
    """One path along x, a station every 0.5 m, on the DTM `profile`."""
    n = len(profile)
    x = 0.5 * np.arange(n)
    st = {"x": x, "y": np.zeros(n), "s": x, "width": np.full(n, 2.0), "seg": np.zeros(n, int), "z_tlm": zt,
          "node": np.r_[0, np.full(n - 2, -1), 1]}
    segs = [{"first": 0, "n": n, "kind": "path", "bridge": False, "nodes": (0, 1), "tlm": "t", "lc": 12.0, "structure": ""}]
    return segs, st, np.array([[0.0, 0.0], [x[-1], 0.0]])


def _solve(monkeypatch, tmp_path, profile, zt):
    segs, st, nodes = _path(profile, zt)
    x = st["x"]
    dtm = types.SimpleNamespace(sample=lambda a, b: np.interp(a, x, profile))
    monkeypatch.setattr(network_surface.network, "load", lambda: (segs, st, nodes))
    monkeypatch.setattr(network_surface.Grid, "load", staticmethod(lambda f: dtm))
    monkeypatch.setattr(network_surface, "cantonale_hold", lambda s: (np.zeros(len(x), bool), np.full(len(x), np.nan)))
    monkeypatch.setattr(network_surface, "manual_bridges", lambda: {})
    monkeypatch.setattr(network_surface, "WORK", str(tmp_path))
    return network_surface.solve(verbose=False)[0]


def _ramp():
    # a steep ramp down (20 m, kept by the fit), then heights of an embankment that no smooth line follows
    x = 0.5 * np.arange(161)
    d = np.where(x < 20, 300 - 0.9 * x, 300 + np.random.default_rng(4).uniform(-8, 8, len(x)))
    return d, np.interp(x, [0, 20, 80], [300, 282, 282])


def test_a_path_under_a_railway_stays_near_the_ground(monkeypatch, tmp_path):
    d, zt = _ramp()
    monkeypatch.setattr(network_surface, "RUNAWAY", 1e9)
    before = _solve(monkeypatch, tmp_path, d, zt)
    monkeypatch.setattr(network_surface, "RUNAWAY", 10.0)
    after = _solve(monkeypatch, tmp_path, d, zt)
    assert np.abs(before - zt).max() > 15                       # the fault
    assert np.abs(after - zt).max() < 2


def test_a_plain_path_is_not_touched(monkeypatch, tmp_path):
    x = 0.5 * np.arange(161)
    d = 300 + 3 * np.sin(x / 15)
    a = _solve(monkeypatch, tmp_path, d, d + 1.0)
    monkeypatch.setattr(network_surface, "RUNAWAY", 1e9)
    assert np.array_equal(a, _solve(monkeypatch, tmp_path, d, d + 1.0))


def test_runaway_takes_the_whole_line_but_not_held_or_bridge_stations():
    z = np.array([0.0, 50.0, 0.0, 0.0, 90.0])
    d = np.zeros(5)
    zt = np.array([1.0, np.nan, 40.0, 1.0, 1.0])
    sel, h = network_surface.runaway(z, d, zt, np.array([1.0, 1, 1, 1, 0]), np.zeros(5, bool), np.array([0, 0, 0, 1, 1]), np.zeros(5, bool))
    assert sel.tolist() == [True, True, True, False, False]
    assert h[:3].tolist() == [1.0, 0.0, 0.0]                    # no TLM height, or one far off the ground: the DTM


# ---------------------------------------------------------------- tunnels.mound beside a road
def _mound(road_edge):
    """The ground raised over a tube along x (half width 3 m, shell 6 m high); a road from y = road_edge on."""
    sq, n = 1.5, 41
    ter = types.SimpleNamespace(x0=-30.0, y0=-30.0, sq=sq, n=n, z0=0.0, maxh=100.0, h=np.zeros((n, n)),
                                q=np.zeros((n, n), np.uint16))
    s = np.arange(-30.0, 30.1, 1.0)
    tb = types.SimpleNamespace(s=s, P=np.column_stack([s, 0 * s, 0 * s]), hw_out=3.0, wall=4.0, floor=np.zeros(len(s)), box=False,
                               gallery=np.zeros(len(s), bool), grow=0.0,
                               extrados=lambda a: np.full(np.shape(a), 6.0),
                               local=lambda p: (p[:, 0], p[:, 1], np.clip(np.round(p[:, 0] + 30).astype(int), 0, len(s) - 1)))
    tops = types.SimpleNamespace(height=lambda x, y, kind, z, dz: 0.0 if kind == "road" and y >= road_edge else np.nan)
    tunnels.mound(tb, ter, tops)
    return ter.h, ter.y0 + sq * np.arange(n)


def test_mound_leaves_the_square_beside_a_road_alone():
    h, y = _mound(5.0)
    assert h[:, 20][np.abs(y) < 3].min() > 6                    # over the tube the ground is raised
    assert h[:, 20][(y > 3.4)].max() == 0                       # 4.5 m is one square before the road's edge
    assert h[:, 20][(y < -3.4) & (y > -5)].max() > 0            # the other side, without a road, still slopes


# ---------------------------------------------------------------- fences on walls
def test_a_fence_stays_on_its_wall_between_two_vertices(monkeypatch):
    """A wall 20 m long with a vertex every 2 m, its top at 5 m, the ground at 3 m; the fence runs along its middle."""
    import guardrail_mesh
    monkeypatch.setattr(guardrail_mesh, "drop_doubles", lambda items, *a: (items, 0))
    x = np.arange(0.0, 20.1, 2.0)
    V = np.r_[np.column_stack([x, 0 * x]), np.column_stack([x[::-1], 0 * x + 0.4])]
    zt = np.full(len(V), 5.0)
    feet = [(shapely.Polygon(V), V, zt - 2, zt, zt)]
    pts = [[a, 0.2, 9.0] for a in np.arange(0.0, 25.1, 0.5)]
    out = np.array(fences.rebase([{"kind": "fence", "pts": pts}], feet, lambda a, b: np.full(len(a), 3.0))[0]["pts"])
    assert (out[out[:, 0] <= 20, 2] == 5.0).all()               # it went down to 3 m between the vertices
    assert (out[out[:, 0] > 21, 2] == 3.0).all()


def test_wall_tops_makes_no_edge_between_two_rings():
    V = np.array([[0, 0], [10, 0], [10, 10], [0, 10], [4, 4], [6, 4], [6, 6], [4, 6]], float)
    P, _ = fences.wall_tops([(shapely.Polygon(V[:4], [V[4:]]), V, np.zeros(8), np.zeros(8), np.zeros(8))])
    assert shapely.distance(shapely.Polygon(V[:4], [V[4:]]).boundary, shapely.points(P)).max() < 0.05


# ---------------------------------------------------------------- walls, petrol stations, names
def test_roadside_walls_of_the_malcantone_stay_out_of_a_zone(monkeypatch):
    def run(x):
        return {"side": "L", "s0": x, "s1": x + 20.0, "pts": [[x + 0.5 * k, 0.0, 0.0, 2.0] for k in range(41)]}
    runs = [run(0.0), run(5000.0)]
    assert len(walls.roadside_runs(runs)) == 2                  # the Malcantone level: all of them
    monkeypatch.setattr(area, "ZONE", {"level": "ti_x"})
    monkeypatch.setattr(area, "zone_box", lambda: shapely.box(4000, -1000, 6000, 1000))
    out = walls.roadside_runs(runs)
    assert len(out) == 1 and out[0]["s0"] == 5000.0


@pytest.mark.parametrize("x0, x1, want", [(0.0, 7.0, True), (13.6, 20.0, False), (30.0, 40.0, False)])
def test_no_new_canopy_over_a_roof_of_the_survey(x0, x1, want):
    t = np.array([[[x0, 0, 5], [x1, 0, 5], [x1, 9, 5]], [[x0, 0, 5], [x1, 9, 5], [x0, 9, 5]]], float)
    M = types.SimpleNamespace(t=t, nz=np.ones(2))
    assert fuel_stations.under_roof(M, shapely.box(0, 0, 14, 9)) is want


@pytest.mark.parametrize("grade, built", [(0.0, True), (0.1, True), (0.6, False)])
def test_no_new_canopy_on_a_bank(grade, built):
    """A road along x at y = 0, the ground beside it (all paved) rises by `grade` from it."""
    x = np.arange(-40.0, 40.1, 1.0)
    P = np.column_stack([x, 0 * x])
    roads = types.SimpleNamespace(P=P, T=np.tile([1.0, 0.0], (len(x), 1)), W=np.full(len(x), 6.0), tree=cKDTree(P))
    paved = types.SimpleNamespace(height=lambda a, b, which: np.zeros(len(a)))
    ground = types.SimpleNamespace(blocked=lambda poly, carriage: None, site=types.SimpleNamespace(paved=paved),
                                   height=lambda a, b: grade * np.asarray(b))
    assert (fuel_stations.new_canopy(ground, roads, np.array([0.0, 12.0])) is not None) is built


@pytest.mark.parametrize("name", ["KFC", "AXA", "Axa Winterthur", "Garage Peugeot Vizzardi", "Lexus Service",
                                  "Fiorenzo Tommasi Moto (Honda)", "CASA"])
def test_chains_never_under_their_real_name(name):
    b = shopfronts.brand_of({"name": name}, "shop")
    assert b and not any(w in shopfronts.BRANDS[b][1].lower() for w in ("kfc", "axa", "peugeot", "lexus", "honda", "casa"))


@pytest.mark.parametrize("name", ["Casa Mia", "Pizza Taxa", "Bar Relax"])
def test_other_names_are_no_chain(name):
    assert shopfronts.brand_of({"name": name}, "shop") is None
