"""pensilina.py and pensilina_case.py: the bus terminal of Lugano and the houses round it (Ticino zone ti_1_0)."""
import json, os
import numpy as np
import shapely
import case_kit
import facciate
import luoghi
import pensilina
import pensilina_case
import zone_steps

PARTS = ((pensilina, (pensilina.Pensilina,)), (pensilina_case, pensilina_case.FACADES))


class Flat:
    def __call__(self, x, y):
        return 274.5


def built(P, A):
    b = P()
    b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
    b.build(A, Flat())
    return b


def test_nothing_outside_lugano(tmp_path, capsys):
    assert pensilina.pensilina_step(str(tmp_path)) == pensilina.lights_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_every_part_builds_with_its_textures():
    for mod, parts in PARTS:
        files, A = mod.textures()
        mats = {m["name"].replace("mp_g_", "mp_kit_"): m for m in mod.materials("g", "art/shapes/g")}
        for P in parts:
            b = built(P, A)
            assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= set(mats) | {facciate.PLASTER}, P.__name__
        used = {str(v).rsplit("t_g_", 1)[1][:-4] for m in mats.values() for v in m["Stages"][0].values() if "t_g_" in str(v)}
        assert used <= set(files) | {"atlas"}


def test_a_bus_passes_under_the_canopy():
    """Nothing solid lower than 2.9 m over the three bus lanes and Corso Pestalozzi."""
    _, A = pensilina.textures()
    b = built(pensilina.Pensilina, A)
    P = np.concatenate([np.asarray(L[0], float).reshape(-1, 3, 3) for L in b.m.parts.values()])
    u, v = b.F.uv(P)
    low = P[..., 2].min(1) < 274.5 + 2.9
    assert low.any()                                          # the platforms, the kiosks
    for v0, v1 in ((-4.0, 3.0), (8.4, 12.5), (17.5, 24.0)):
        over = (v.max(1) > v0) & (v.min(1) < v1) & (u.max(1) > 0) & (u.min(1) < pensilina.L)
        assert over.any() and not (over & low).any(), (v0, v1)


def test_houses_are_kept_from_case_auto_and_lie_in_the_box_of_the_step():
    places = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in places if p["kind"] == "lugano"]).buffer(0.5)
    box = shapely.box(*zone_steps.PLACES["pensilina"][0])
    fronts = [b for b in (F() for F in pensilina_case.FACADES) if hasattr(b, "push_back")]
    assert len(fronts) > 20
    for b in fronts:
        q = shapely.Point(b.F.W(b.outline().bounds[2] / 2, -2.0, 0.0)[:2])
        assert area.contains(q) and box.contains(q), type(b).__name__
    assert all(box.contains(shapely.Point(t[:2])) for t in pensilina_case.TREES)
    walls = shapely.unary_union([luoghi.outline(p) for p in places if p["name"] == "terminale_bus"])
    assert not any(walls.buffer(-1.0).contains(shapely.Point(t[:2])) for t in pensilina_case.TREES)


def test_lights_leave_the_canopy_once(tmp_path):
    d = tmp_path / "levels" / pensilina.LEVEL_NAME / "main" / "MissionGroup" / "props" / "traffic_lights"
    d.mkdir(parents=True)
    at = lambda u, v: [float(x) for x in pensilina.FRAME.W(u, v, 274.7)]
    rows = [{"shapeName": "/art/shapes/objects/s_trafficlight_boom_sn.dae", "position": at(u, v)} for u, v in ((1.7, 4.3), (68.1, 3.6), (4.6, -9.2))]
    f = d / "items.level.json"
    f.write_text("".join(json.dumps(r) + "\n" for r in rows))
    os.link(f, tmp_path / "original.json")
    assert pensilina.move_lights(str(tmp_path)) == 2 and pensilina.move_lights(str(tmp_path)) == 0
    new = [json.loads(l)["position"] for l in f.read_text().splitlines()]
    u = [float(pensilina.FRAME.uv(np.array(p))[0]) for p in new]
    assert u[0] < 0 and u[1] > pensilina.L and new[2] == rows[2]["position"]
    assert len({tuple(json.loads(l)["position"]) for l in (tmp_path / "original.json").read_text().splitlines()} & {tuple(p) for p in new}) == 1
