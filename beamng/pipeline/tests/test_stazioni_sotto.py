"""stazioni_sotto.py: what the old level has under a station's floors goes, on a small level with a real .ter and Collada."""
import json
import os

import numpy as np
import pytest
import shapely

import bng
import breno
import compile_shapes
import config
import stazioni_sotto as so
import stazioni_ticino as st
from stazione_ponte_tresa import Terrain

LV = f"levels/{config.LEVEL_NAME}"
F = breno.Frame((40.0, 40.0), (44.0, 43.0))            # turned against the terrain grid
DECK = so.Deck(shapely.box(0, 0, 20, 6), 10.0)
RAMP = so.Deck(shapely.box(0, -4, 20, 0), lambda u, v: 9.5 + 0.5 * np.clip((v + 4) / 4, 0, 1))


def sheet(mb, mat, u0, u1, v0, v1, z, n=7):
    """A paved sheet in the frame, z(u, v), as n x n quads."""
    U, V = np.meshgrid(np.linspace(u0, u1, n), np.linspace(v0, v1, n))
    P = F.W(U.ravel(), V.ravel(), z(U, V).ravel())
    i = np.arange(n * n).reshape(n, n)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    mb.add(mat, P, uvs=np.stack([U.ravel(), V.ravel()], -1) / 4, normals=np.tile([0.0, 0, 1], (n * n, 1)),
           tris=np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]))


@pytest.fixture
def level(tmp_path):
    root, lv = str(tmp_path), os.path.join(str(tmp_path), LV)
    n, sq = 64, 1.5
    X, Y = np.meshgrid(np.arange(n) * sq, np.arange(n) * sq)
    u, v = F.uv(np.stack([X, Y], -1))
    H = 9.8 + 0.4 * np.sin(u / 3) * np.cos(v / 2)
    H[(u > 8) & (u < 12) & (v > 2) & (v < 4)] = 14.0                    # not a bump: it stays
    os.makedirs(lv)
    with open(os.path.join(lv, "theTerrain.ter"), "wb") as f:
        f.write(b"\x09" + np.uint32(n).tobytes() + np.round(H / 100 * 65535).astype("<u2").tobytes() + bytes(n * n)
                + np.uint32(1).tobytes() + b"\x05Grass")

    def group(name, rows):
        p = os.path.join(lv, "main", "MissionGroup", *name.split("/"), "items.level.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write("".join(json.dumps(r) + "\n" for r in rows))
    group("level_objects/terrain", [{"class": "TerrainBlock", "position": [0, 0, 0], "maxHeight": 100.0, "squareSize": sq,
                                     "terrainFile": f"/{LV}/theTerrain.ter"}])

    def shape(grp, name, mb, **kw):
        mb.write_dae(os.path.join(lv, "art", "shapes", name + ".dae"), name="x", origin=(32.0, 32.0, 0.0), **kw)
        group(grp, [{"class": "TSStatic", "shapeName": f"/{LV}/art/shapes/{name}.dae", "position": [32.0, 32.0, 0.0]}])
    yard, far, rail = bng.MeshBuilder(), bng.MeshBuilder(), bng.MeshBuilder()
    old = lambda U, V: 9.9 + 0.3 * np.sin(U / 2)
    sheet(yard, "mp_hard_asphalt", -8, 28, -9, 9, old, 25)
    sheet(yard, "mp_path_paved", 14, 19, 1, 3, lambda U, V: 9.8 + (U - 14) * 1.0)     # a flight up to a footbridge
    sheet(far, "mp_hard_asphalt", -8, 28, -9, 9, old, 4)
    sheet(rail, "mp_ballast", -8, 28, 5, 9, lambda U, V: 10.2 + 0 * U)
    shape("roads/surfaces", "road", yard, lods=[(1, far)])
    shape("railway", "rail", rail)
    wall = bng.MeshBuilder()
    for a, b in ((5.6, 5.9), (8.0, 8.3)):                               # a low one in the platform, one beside it
        sheet(wall, "mp_wall_stone_top", 2, 18, a, b, lambda U, V: 10.4 + 0 * U, 5)
    shape("walls", "wall", wall)
    return root


def tris(root, name):
    zi = bng.LevelFiles(root)
    ext = ".dae" if f"{LV}/art/shapes/{name}.dae" in zi.NameToInfo else ".cdae"
    X = so._top_tris(zi, f"{LV}/art/shapes/{name}{ext}", np.array([32.0, 32.0, 0.0]))
    u, v = F.uv(X)
    return np.stack([u, v, X[..., 2]], -1)


def up_area(X, box=None):
    a = 0.0
    for t in X:
        d = so._area(t)
        if d > 1e-6:
            p = shapely.Polygon(t[:, :2])
            a += p.area if box is None else p.intersection(box).area
    return a


@pytest.mark.parametrize("compiled", [False, True], ids=["dae", "cdae"])
def test_nothing_old_is_left_above_the_floors(level, compiled, monkeypatch):
    if compiled:
        monkeypatch.setenv("MAGLIASO_CDAE", "1")
        compile_shapes.compile_shapes_step(level, workers=1)
    before, wall0 = tris(level, "road"), tris(level, "wall")
    ext = "cdae" if compiled else "dae"
    rail = open(os.path.join(level, LV, "art", "shapes", "rail." + ext), "rb").read()
    zi = bng.LevelFiles(level)
    H0 = Terrain(zi, LV).q.copy()
    stats = so.clear(level, LV, F, [DECK, RAMP])
    H1 = Terrain(zi, LV).q
    assert stats["terrain_vertices"] > 20 and stats["terrain_left"] > 0 and (H1 <= H0).all()
    # the terrain: nothing above the floors, nothing changed two squares away from them
    ter = Terrain(zi, LV)
    ter.keep_original((3, 3, 90, 90))
    for d in (DECK, RAMP):
        for u in np.arange(0.05, 20, 0.7):
            for v in np.arange(d.poly.bounds[1] + 0.05, d.poly.bounds[3], 0.45):
                if not (5 < u < 15 and -0.5 < v < 6):                   # the hill that stays
                    assert ter.height(*F.W(u, v, 0)[:2]) < d.z(u, v) - 0.03, (u, v)
    n = np.arange(64) * 1.5
    u, v = F.uv(np.stack(np.meshgrid(n, n), -1))
    away = ~shapely.contains_xy(shapely.box(0, -4, 20, 6).buffer(2.2), u, v)
    assert (H1[away] == H0[away]).all()
    # the yard: whole outside the floors, gone inside but for the flight of stairs
    after = tris(level, "road")
    both = shapely.box(0, -4, 20, 6)
    assert abs(up_area(after) - up_area(after, both) - (36 * 18 - 200)) < 0.05
    assert abs(up_area(after, both) - 10.0) < 0.05                    # the flight, 5 x 2 m, whole
    assert up_area(before, both) > 205
    # the step where the old yard stood higher than the floor is closed, down to the floor
    vert = [t for t in after if abs(so._area(t)) < 1e-4 and np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) > 1e-3]
    assert vert and all(both.boundary.distance(shapely.Point(p)) < 2e-3 for t in vert for p in t[:, :2])
    # the wall in the platform is gone, the one beside it whole; the railway is the same file
    w = tris(level, "wall")
    assert abs(up_area(w) - 16 * 0.3) < 0.02 and w[:, :, 1].min() > 7.9 and up_area(wall0) > 9.5
    assert open(os.path.join(level, LV, "art", "shapes", "rail." + ext), "rb").read() == rail
    # a second run finds nothing to do
    again = so.clear(level, LV, F, [DECK, RAMP])
    assert again["terrain_vertices"] == 0 and not again["cut"]


def test_a_stand_in_is_left_whole_and_the_compiled_shape_cut(level, monkeypatch):
    """swap_buildings.py: a cut makes new corners, which a stand-in cannot carry back to its compiled shape."""
    import dae2cdae
    import swap_buildings as sb
    dae = os.path.join(level, LV, "art", "shapes", "road.dae")
    was = open(dae, "rb").read()
    open(dae[:-4] + ".cdae", "wb").write(dae2cdae.compile_bytes(was))
    monkeypatch.setattr(so, "PUT_OFF", [])
    so.clear(level, LV, F, [DECK])
    assert open(dae, "rb").read() == was and so.PUT_OFF
    os.remove(dae)
    cut = so.cut_put_off(level)
    assert cut[f"{LV}/art/shapes/road.cdae"] > 0
    V, _, T, _, _ = sb.corners(sb.cdae.read(dae[:-4] + ".cdae"), sb.level_meshes(sb.cdae.read(dae[:-4] + ".cdae"))[0])
    X = V[T] + (0, 0, 0)
    uv = np.stack(F.uv(X.mean(1)[:, :2]), 1)
    inside = shapely.contains_xy(DECK.poly.buffer(-0.05), uv[:, 0], uv[:, 1])
    assert len(T) and not (inside & (X[:, :, 2].mean(1) > DECK.z(uv[:, 0], uv[:, 1]))).any()


def test_the_cut_shape_can_be_compiled(level):
    import dae2cdae
    so.clear(level, LV, F, [DECK, RAMP])
    assert dae2cdae.compile_bytes(open(os.path.join(level, LV, "art", "shapes", "road.dae"), "rb").read())


def test_top_is_the_paving_or_the_ground(level):
    top = so.Top(level, LV, (30, 30, 60, 60))
    assert abs(top(*F.W(10.0, -6.0, 0)[:2]) - max(9.9 + 0.3 * np.sin(5.0), top.ter.height(*F.W(10.0, -6.0, 0)[:2]))) < 0.03


@pytest.mark.parametrize("C", [C for C, _ in st.STATIONS], ids=lambda C: C.NAME)
def test_columns_and_benches_stand_on_a_floor(C, monkeypatch):
    """Lugano's platform 4 and Mendrisio's platform 1 had columns and benches over a notch of the outline."""
    class A:
        def uv(self, name):
            return [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    b, pts = C(), []
    canopy = st.canopy
    monkeypatch.setattr(st, "canopy", lambda m, d, P, zt, th, columns, zp, **k: (pts.extend((c, zp) for c in columns),
                                                                                canopy(m, d, P, zt, th, columns, zp, **k)))
    b.m, b.d = st.ck.Mesh(b.F), st.ck.Mesh(b.F)
    b.build(A(), lambda x, y: b.G)
    assert len(b.m.decks) >= 2 and pts
    for (u, v), zp in pts:
        if (C.NAME, round(u, 1)) != ("mendrisio", -19.6):               # two columns of the canopy's arm on the square
            assert any(d.poly.contains(shapely.Point(u, v)) for d in b.m.decks), (C.NAME, u, v)
