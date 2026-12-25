"""ascona.py and its parts: the lake front of Ascona by hand (Ticino zone ti_m1_2)."""
import json
import os
import numpy as np
import pytest
import shapely
import ascona
import ascona_centro
import ascona_est
import ascona_kit
import ascona_ovest
import ascona_riva
import cartelloni
import case_kit
import facciate
import luoghi
import zone_steps

MODS = (ascona_ovest, ascona_centro, ascona_est)
FRONTS = [F for m in MODS for F in m.FACADES]


class Flat:
    def __call__(self, x, y):
        return 197.0


def test_nothing_outside_ascona(tmp_path, capsys):
    assert ascona.ascona_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("mod", MODS, ids=lambda m: m.__name__)
def test_every_part_builds_with_its_textures(mod):
    files, A = ascona_kit.textures(1928, mod.pictures)
    mats = facciate.materials("g", "art/shapes/g")
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in mats}
    for P in mod.FACADES:
        b = P()
        b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
        b.build(A, Flat())
        assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known | {"mp_plaster", facciate.PLASTER}, P.__name__


def test_the_fronts_are_kept_from_case_auto():
    """1 m behind the middle of every house front lies ground of dati/luoghi_ticino.json, in the box of the step."""
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "ascona"]).buffer(1.0)
    box = shapely.box(*zone_steps.PLACES["ascona"][0])
    out = []
    for b in (F() for F in FRONTS):
        q = shapely.Point(b.F.W(b.outline().bounds[2] / 2, -1.0, 0.0)[:2])
        assert box.contains(q), type(b).__name__
        if not area.contains(q):
            out.append(type(b).__name__)
    assert set(out) <= {"Giardino", "GiardinoCastello"}, out        # garden walls, no house behind them


def test_quay_trees_and_boards_lie_in_their_boxes():
    box = shapely.box(*zone_steps.PLACES["ascona"][0])
    assert all(box.contains(shapely.Point(p[:2])) for p in ascona_riva.QUAY + ascona_riva.PLANES + ascona_riva.PALMS)
    for c in ((-7890, 17760), (-8060, 17900)):
        assert cartelloni.in_square(c, "ti_m1_2") and not cartelloni.in_square(c, "magliaso_pura")


def _front(b, v):
    return [float(x) for x in b.F.W(b.outline().bounds[2] / 2, v, 197.0)]


def test_street_objects_before_the_houses_go(tmp_path):
    d = tmp_path / "levels" / ascona.LEVEL_NAME / "forest"
    d.mkdir(parents=True)
    b = next(x for x in (F() for F in FRONTS) if hasattr(x, "push_back"))
    near, far = _front(b, 3.0), [-7000.0, 17000.0, 197.0]
    f = d / "prop_italy_x.forest4.json"
    f.write_text("".join(json.dumps({"pos": p}) + "\n" for p in (near, far)))
    os.link(f, tmp_path / "original.json")
    assert ascona.clear_front(str(tmp_path), FRONTS) == 1
    assert [json.loads(ln)["pos"] for ln in f.read_text().splitlines()] == [far]
    assert len((tmp_path / "original.json").read_text().splitlines()) == 2          # a cp -al copy: the original stays


def test_only_the_boards_in_the_old_town_go(tmp_path):
    import bng
    lvl = tmp_path / "levels" / ascona.LEVEL_NAME
    (lvl / "main/MissionGroup/props/cartelloni").mkdir(parents=True)
    (lvl / "art").mkdir()
    rows = []
    for k, tris in (("in", [(-7890, 17760)]), ("mix", [(-7890, 17760), (-7700, 17760)]), ("out", [(-7700, 17760)])):
        mb = bng.MeshBuilder()
        for x, y in tris:
            mb.add("board", np.array([[x, y, 198], [x + 1, y, 198], [x, y, 199.]]))
        p = lvl / "art" / f"{k}.dae"
        mb.write_dae(str(p), name=k, origin=(0, 0, 0), orient=False)
        rows.append({"shapeName": f"/levels/{ascona.LEVEL_NAME}/art/{k}.dae", "position": [0, 0, 0]})
    g = lvl / "main/MissionGroup/props/cartelloni/items.level.json"
    g.write_text("".join(json.dumps(r) + "\n" for r in rows))
    ascona.no_boards(str(tmp_path))
    assert [json.loads(ln)["shapeName"].rsplit("/", 1)[1] for ln in g.read_text().splitlines()] == ["mix.dae", "out.dae"]
    assert not (lvl / "art/in.dae").exists() and 'count="1"' in (lvl / "art/mix.dae").read_text()


def test_nothing_of_the_quay_stands_on_a_lane():
    lane = shapely.LineString(np.array(ascona_riva.QUAY)[:, :2]).buffer(3.0)
    free = ascona_riva.spots([], Flat())
    held = ascona_riva.spots([lane], Flat())
    assert str(free) != str(held)
