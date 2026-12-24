"""bank_ground: the banks as whole pieces, in the direction they fall, on small layer maps and levels made here."""
import io
import json
import os

import numpy as np
import pytest
from PIL import Image

import bank_ground as bg
import ground_colours
from test_one_ground import LV, N, SQ, level, sheet, terrain

NAMES = ["ForestFloor", "ForestFloorVerge", "Grass", "GrassVerge", "Bank", "BankWood", "Rock", "Asphalt"]
ALL = NAMES + list(bg.FALL)
I = {n: i for i, n in enumerate(ALL)}
FALLS = [I[n] for n in bg.FALL]


def steep(deg):
    """The steepness of ground of deg degrees, as _steepness gives it."""
    return np.rint(-100 * np.log(np.cos(np.radians(deg)))).astype(np.uint8)


def wood_and_meadow():
    """256 x 256 vertices: wood (x < 128) and meadow, a strip of grass along a road through the wood; flat."""
    lay = np.full((256, 256), I["ForestFloor"], np.uint8)
    lay[:, 128:] = I["Grass"]
    lay[20:26] = I["Asphalt"]
    lay[26:28] = I["GrassVerge"]
    return lay, np.zeros(lay.shape), np.zeros(lay.shape, np.uint8)


def test_a_bank_is_a_whole():
    lay, deg, k = wood_and_meadow()
    deg[28:60, 20:90] = 47                                         # a cut slope of about the limit ...
    deg[34:56, 30:80] = 58
    deg[40:42, 50:52] = 30                                         # ... with a flat spot in it
    deg[100, 40] = 70                                              # one steep vertex alone
    rng = np.random.default_rng(1)
    lay[(rng.random(lay.shape) < 0.3) & (deg > 40)] = I["Bank"]    # the mosaic the terrain had
    lay[150, 60], lay[150, 200], lay[170:172, 60] = I["Bank"], I["Bank"], I["Rock"]
    k[:] = 3
    new, rep = bg.bank_layers(lay, ALL, steep(deg), k)
    fall = np.isin(new, FALLS)
    assert fall[30:58, 24:86].all() and set(np.unique(new[fall])) == {FALLS[3]}
    assert not fall[deg == 0].any() and new[100, 40] in (I["ForestFloor"], I["ForestFloorVerge"]) and rep["pieces"] == 1
    assert rep["left"] == 0 and rep["pieces_before"] > 100
    assert new[150, 60] == I["ForestFloorVerge"] and new[150, 200] == I["GrassVerge"]              # without their plants
    assert (new[170:172, 60] == I["ForestFloorVerge"]).all()
    assert (new[20:26] == I["Asphalt"]).all()


def test_the_bank_of_a_meadow_is_a_meadow():
    lay, deg, k = wood_and_meadow()
    deg[100:112, 180:220] = 58
    lay[100:112, 180:220] = I["Bank"]
    lay[105:107, 180:220] = I["ForestFloor"]                       # a strip of the wood's litter on it
    new, rep = bg.bank_layers(lay, ALL, steep(deg), k)
    assert np.isin(new[90:120, 170:230], [I["Grass"], I["GrassVerge"]]).all() and rep["bank"] == rep["left"] == 0


@pytest.mark.parametrize("dx, dy, want", [(1, 0, 0), (0, 1, 4), (1, 1, 2), (1, -1, 6), (-1, 0, 0)])
def test_the_direction_a_bank_falls_along(tmp_path, dx, dy, want):
    f = np.sqrt(3) / np.hypot(dx, dy)                              # 60 degrees
    root = level(tmp_path, lambda x, y: 50 + np.clip(((x - 96) * dx + (y - 96) * dy) * f, -45, 45), [], names=NAMES)
    bg._init(root)
    _, v, k = bg._steepness((0, 0))
    m = slice(60, 69)
    assert np.abs(v[m, m].astype(int) - steep(60)).max() <= 1 and (k[m, m] == want).all()


def test_the_step_in_the_ground_under_a_wall_is_no_bank(tmp_path):
    root = level(tmp_path, lambda x, y: 30 + np.where(x > 90, 8, 0), [
        ("walls", "walls/walls_a", "mp_wall_stone_top", sheet(89, 92, 0, 90, lambda x, y: 38.2 + 0 * x))], names=NAMES)
    bg._init(root)
    v = bg._steepness((0, 0))[1]
    assert v[5:55].max() == 0 and v[70:120, 58:64].max() > steep(70)


def small(monkeypatch):
    monkeypatch.setattr(bg, "TEX", 128)
    monkeypatch.setattr(bg, "PER_M2", dict(leaves=25, stones=5, twigs=1))


def test_the_pictures(monkeypatch):
    small(monkeypatch)
    for k in (0, 3):
        p = {kind: np.asarray(Image.open(io.BytesIO(data))).astype(float) for _, kind, data in bg.picture(k)}
        b, nm = p["b"], p["nm"]
        # the litter's own mean, no holes, and the first row and column go on where the last ones end
        assert np.abs(b.mean((0, 1)) - ground_colours.TEX_MEAN["t_forest_ground"]).max() < 2.5
        assert ((b == 0) | (b == 255)).mean() < 0.02 and np.abs(nm[..., :2].mean((0, 1)) - 128).max() < 3
        for ax in (0, 1):
            d = np.abs(np.diff(b, axis=ax, append=b.take([0], ax))).mean((1 - ax, 2))
            assert d[-1] < 1.6 * d[:-1].mean()


def test_the_whole_step(tmp_path, monkeypatch):
    small(monkeypatch)
    g = np.arange(N) * SQ
    X, _ = np.meshgrid(g, g)
    lay = np.where((X > 80) & (X < 110), I["Bank"], I["ForestFloor"])
    mats = {n: dict({"class": "TerrainMaterial", "internalName": n, "groundmodelName": n.upper(), "baseColorBaseTex": n + ".png"},
                    **{s: 128 for s in ground_colours.SIZES}) for n in NAMES}
    root = level(tmp_path, lambda x, y: 20 + np.clip(x - 80, 0, 30) * 1.7, [], lay=lay, mats=mats, names=NAMES)
    r = bg.bank_ground_step(root, workers=1)
    t = terrain(root)
    assert t.names == ALL and r["layers"] == len(ALL) <= bg.MAX_LAYERS
    assert (t.lay[10:110, 56:72] == I["BankFall0"]).all() and not (t.lay == I["Bank"]).any()

    def files():
        return {os.path.relpath(os.path.join(d, f), root): open(os.path.join(d, f), "rb").read()
                for d, _, fs in os.walk(root) for f in fs}
    one = files()
    m = {a["internalName"]: a for a in json.loads(one[f"{LV}/art/terrains/main.materials.json"]).values()}
    for i, n in enumerate(bg.FALL):
        assert m[n]["baseColorBaseTex"] == "ForestFloor.png" and ground_colours.family(n) == "ForestFloor"
        assert all(f"{LV}/" + bg.PICTURES % (i, kind) in one for kind in ("b", "nm"))
    assert m["BankWood"]["baseColorBaseTex"] == "ForestFloor.png" and m["BankWood"]["groundmodelName"] == "BANKWOOD"
    bg.bank_ground_step(root, workers=1)                           # idempotent
    assert files() == one
