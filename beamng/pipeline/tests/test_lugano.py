"""lugano.py and its parts: Piazza della Riforma, the LAC and the lake promenade (Ticino zone ti_1_0)."""
import json, math, os
import numpy as np
import shapely
import pytest
import bng
import cartelloni
import case_kit
import facciate
import luoghi
import licei_lugano
import liceo_due
import liceo_uno
import lugano
import lugano_casino
import lugano_indipendenza
import lugano_lac
import lugano_lago
import lugano_manzoni
import lugano_riforma
import lugano_riva
import lugano_vela
import optimize_level
import piazza_dante
import piazza_dante_case
import portici
import san_lorenzo
import via_nassa_nord
import via_nassa_sud
import zone_steps


class Flat:
    def __call__(self, x, y):
        return 272.0


def test_nothing_outside_lugano(tmp_path, capsys):
    assert lugano.lugano_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


def test_facades_look_away_from_their_house():
    """v (left of a to b) points out: the middle of the town hall lies behind each of its fronts."""
    c = np.array([6347.0, 1418.0, 0.0])
    for F in lugano_riforma.FACADES[:4]:
        assert F.F.uv(c)[1] < 0, F.__name__


def test_every_part_builds_with_its_textures():
    for mod, parts in ((lugano_riforma, lugano_riforma.FACADES), (lugano_lac, lugano_lac.PARTS),
                       (lugano_vela, lugano_vela.FACADES), (lugano_manzoni, lugano_manzoni.FACADES),
                       (lugano_casino, lugano_casino.PARTS), (lugano_indipendenza, lugano_indipendenza.FACADES),
                       (piazza_dante, piazza_dante.FACADES), (piazza_dante_case, piazza_dante_case.FACADES),
                       (san_lorenzo, san_lorenzo.FACADES), (via_nassa_nord, via_nassa_nord.CASE), (via_nassa_sud, via_nassa_sud.CASE)):
        files, A = mod.textures()
        mats = getattr(mod, "materials", piazza_dante.materials if mod in (piazza_dante_case, via_nassa_nord, via_nassa_sud) else facciate.materials)("g", "art/shapes/g")
        known = {m["name"].replace("mp_g_", "mp_kit_") for m in mats}
        for P in parts:
            b = P()
            b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
            b.build(A, Flat())
            assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known | {"mp_plaster", facciate.PLASTER}, P.__name__


@pytest.mark.parametrize("step, parts, least", [("lugano_riva", lugano_vela.FACADES + lugano_manzoni.FACADES, 50),
                                                ("lugano_casino", lugano_casino.PARTS + lugano_indipendenza.FACADES, 45)])
def test_the_new_fronts_are_kept_from_case_auto(step, parts, least):
    """Every front lies on a house of dati/luoghi_ticino.json: 2 m behind it is ground that case_auto leaves alone."""
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "lugano"]).buffer(0.5)
    box = shapely.box(*zone_steps.PLACES[step][0])
    fronts = [b for b in (F() for F in parts) if hasattr(b, "push_back")]
    assert len(fronts) > least
    for b in fronts:
        q = shapely.Point(b.F.W(b.outline().bounds[2] / 2, -2.0, 0.0)[:2])
        assert area.contains(q) and box.contains(q), type(b).__name__


def test_the_congressi_leave_villa_ciani_alone():
    """The survey's hall goes whole, the wing of the villa behind it and the canopies' neighbours stay."""
    cut = lugano_casino.Congressi().outline()
    assert cut.is_valid and all(cut.contains(shapely.Point(p)) for p in ((6690, 1600), (6715, 1610), (6765, 1625), (6740, 1617)))
    assert not any(cut.contains(shapely.Point(p)) for p in ((6745, 1580), (6750, 1565), (6696, 1654)))


def test_only_the_open_places_cut_fences_and_boards():
    wide = {type(b).__name__ for b in (P() for P in lugano_casino.PARTS) if getattr(b, "WIDE", False)}
    assert wide == {"CasinoForecourt", "Congressi", "Castello", "ParkWall"}


def test_piazza_dante_is_kept_from_case_auto():
    """The same for the square: the new fronts, and the walls the two houses with an open arcade are cut along."""
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "lugano"]).buffer(0.5)
    box = shapely.box(*zone_steps.PLACES["piazza_dante"][0])
    fronts = [b for b in (F() for F in piazza_dante_case.FACADES) if hasattr(b, "push_back")]
    assert len(fronts) == len(piazza_dante_case.FACADES) - 1 > 20      # all but the side of the church that cuts nothing
    Q = [b.F.W(b.outline().bounds[2] / 2, -2.0, 0.0)[:2] for b in fronts]
    for B in (piazza_dante.Minor, piazza_dante.Terravecchia):
        for p, q in zip(B.LINE[:-1], B.LINE[1:]):
            F = case_kit.Frame(p, q)
            Q.append(F.W(math.dist(p, q) / 2, -2.0 if math.dist(p, q) > 4 else -0.5, 0.0)[:2])
    assert all(area.contains(shapely.Point(q)) and box.contains(shapely.Point(q)) for q in Q)


def test_via_nassa_and_the_cathedral_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "lugano"]).buffer(0.5)
    boxes = shapely.unary_union([shapely.box(*b) for b in zone_steps.PLACES["via_nassa"]])
    Q = [b.F.W(b.outline().bounds[2] / 2, -2.0, 0.0)[:2] for b in (F() for F in (*san_lorenzo.FACADES, *via_nassa_nord.CASE, *via_nassa_sud.CASE)) if hasattr(b, "push_back")]
    houses = [H for H in (*via_nassa_nord.CASE, *via_nassa_sud.CASE) if issubclass(H, portici.Portico)]
    for H in houses:
        for p, q in zip(H.LINE[:-1], H.LINE[1:]):
            Q.append(case_kit.Frame(p, q).W(math.dist(p, q) / 2, -min(2.0, math.dist(p, q) / 4), 0.0)[:2])
    assert len(Q) > 60 and len(houses) == 16
    assert not [q for q in Q if not (area.contains(shapely.Point(q)) and boxes.contains(shapely.Point(q)))]


def test_the_arcades_of_via_nassa_are_open():
    """The walls come out from the ground to over the ceiling, a car fits through every house's arches (the passage under the house that stands out is for walkers)."""
    for H in (*via_nassa_nord.CASE, *via_nassa_sud.CASE):
        if issubclass(H, portici.Portico):
            h = H()
            for p, q, n in zip(H.LINE[:-1], H.LINE[1:], H.SIDES):
                if n:
                    assert h.bays(math.dist(p, q), n)[1] > (1.4 if H.TUNNEL else 1.7) and H.ARC.spring > 2.2 and H.ARC.deep >= 2.4, H.__name__
            assert h.G < h.crown() < H.ARC.top < H.Z1, H.__name__


def test_the_open_arcades_take_the_street_wall_and_leave_the_roof():
    """An arcade can be driven under: the wall quads of the level go from the foundations to the eaves, all of them go."""
    for B in (piazza_dante.Minor, piazza_dante.Terravecchia):
        b = B()
        cut = b.shell_outline()
        for p, q in zip(B.LINE[:-1], B.LINE[1:]):
            m = np.array([[(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0.0]])
            assert shapely.contains_xy(cut, *b.F.uv(m)).all()
        assert cut.is_valid and b.ZHI < b.Z1 and 268.0 <= b.ZLO < 273.0


def test_the_fronts_of_a_house_meet_at_its_corners():
    """wrap(): walking round a house with the outside on the left, the new walls end on the same outer corner."""
    square = [(0, 0), (0, 10), (10, 10)]                      # up, then right: the outside on the left, one outer corner
    a, b = (F() for F in lugano_riva.wrap("C", square, 0.0, 9.0, [lambda f: None] * 2))
    La = a.outline().bounds[2] - 0.2
    assert np.allclose(a.F.W(La, facciate.DEPTH, 0)[:2], (-facciate.DEPTH, 10 + facciate.DEPTH))
    assert np.allclose(b.F.W(0, facciate.DEPTH, 0)[:2], (0, 10 + facciate.DEPTH))


def test_an_atlas_that_is_too_small_is_refused():
    with pytest.raises(ValueError):
        lugano_riva.atlas(np.random.default_rng(1), lambda A, rng: [A.put(str(i), case_kit.Image.new("RGBA", (1500, 700))) for i in range(4)])


def test_trees_in_the_new_fronts_go(tmp_path):
    d = tmp_path / "levels" / lugano_lago.LEVEL_NAME / "forest"
    d.mkdir(parents=True)
    F = lugano_vela.FACADES[0]().F
    inside, road = [*map(float, F.W(5, -2, 272)),], [*map(float, F.W(5, 6, 272))]
    f = d / "tree_beech_small_b.forest4.json"
    f.write_text("".join(json.dumps({"pos": p}) + "\n" for p in (inside, road)))
    os.link(f, tmp_path / "original.json")
    assert lugano_riva.clear_trees(str(tmp_path), lugano_vela.FACADES) == 1
    assert [json.loads(l)["pos"] for l in f.read_text().splitlines()] == [road]
    assert len((tmp_path / "original.json").read_text().splitlines()) == 2


def test_quay_and_trees_lie_in_the_box_of_the_step():
    box = shapely.box(*zone_steps.PLACES["lugano"][0])
    assert all(box.contains(shapely.Point(p)) for p in lugano_lago.QUAY)
    road = shapely.LineString([(6227, 1071), (6236, 1180)]).buffer(4.5)
    T = lugano_lago.tree_plan([road])
    assert 120 < len(T) < 260
    assert all(box.contains(shapely.Point(t[:2])) and not road.contains(shapely.Point(t[:2])) for t in T)
    rows = [t for t in T if t[2] < 6]
    assert min(math.hypot(a[0] - b[0], a[1] - b[1]) for i, a in enumerate(rows) for b in rows[:i]) > 1.5


def test_planting_replaces_files_and_keeps_the_original(tmp_path, monkeypatch):
    """A cp -al copy shares its files with the released level: they must be replaced, never written in place."""
    lvl = tmp_path / "levels" / lugano_lago.LEVEL_NAME
    (lvl / "forest").mkdir(parents=True)
    (lvl / "art" / "forest").mkdir(parents=True)
    f = lvl / "forest" / "holm_oak.forest4.json"
    f.write_text(json.dumps({"pos": [6199.5, 998.3, 272.0], "type": "holm_oak"}) + "\n")
    (lvl / "art" / "forest" / "managedItemData.json").write_text("{}")
    keep = tmp_path / "original.json"
    keep.hardlink_to(f)
    monkeypatch.setattr(lugano_lago, "Ground", lambda *a: Flat())
    monkeypatch.setattr(lugano_lago, "carriageways", lambda root: [])
    n = lugano_lago.plant(str(tmp_path))
    rows = [json.loads(l) for g in (lvl / "forest").glob("*.json") for l in g.read_text().splitlines()]
    assert n == len(rows) > 150 and [6199.5, 998.3, 272.0] not in [r["pos"] for r in rows]
    assert "998.3" in keep.read_text() and len(keep.read_text().splitlines()) == 1
    assert set(json.loads((lvl / "art" / "forest" / "managedItemData.json").read_text())) == {"holm_oak", "tree_beech_small_d"}


def test_old_walls_in_front_of_a_facade_go_back_to_its_line(tmp_path):
    b = facciate.building("Prova", (0, 0), (10, 0), 0.0, 9.0, lambda f: None)()
    side = 1.0 if b.F.N[1] > 0 else -1.0
    wall = np.array([[0, .5, 0], [10, .5, 0], [10, .5, 8], [20, .5, 0], [30, .5, 0], [30, .5, 8.]]) * (1, side, 1)
    roof = np.array([[0, .8, 9], [10, .8, 9], [5, -5, 12.]]) * (1, side, 1)
    mb = bng.MeshBuilder()
    mb.add("bld_plaster", wall)
    mb.add("bld_roof_coppi", roof)
    p = str(tmp_path / "a.dae")
    mb.write_dae(p, name="a", origin=(0, 0, 0), orient=False)
    s, n = case_kit.push_back(open(p).read(), np.zeros(3), [b])
    V, _, _, _, parts, _ = optimize_level.parse(s)
    parts = dict(parts)
    y = V[parts["bld_plaster"][:, 0], 1] * side
    assert n == 3 and np.allclose(y, [0, 0, 0, .5, .5, .5])           # the neighbour's wall stays
    assert np.allclose(V[parts["bld_roof_coppi"][:, 0]], roof)        # and so do the eaves
    assert case_kit.push_back(s, np.zeros(3), [b]) == (s, 0)


def test_no_billboard_in_piazza_riforma():
    # the four boards of the build of 2026-12-23 in the square go, those on the road along the lake stay
    for c in ((6308, 1452), (6316, 1460), (6362, 1464), (6368, 1468)):
        assert cartelloni.in_square(c, "ti_1_0") and not cartelloni.in_square(c, "magliaso_pura")
    for c in ((6352, 1388), (6400, 1420), (6432, 1460), (6362, 1530)):
        assert not cartelloni.in_square(c, "ti_1_0")


def test_the_schools_build_with_their_textures():
    for textures, parts in ((liceo_uno.textures_studi, liceo_uno.STUDI), (liceo_uno.textures_parco, liceo_uno.PARCO),
                            (liceo_due.textures, (liceo_due.LiceoDue,))):
        files, A = textures()
        known = {m["name"].replace("mp_g_", "mp_kit_") for m in liceo_uno.lk.materials("g", "art/shapes/g")} | {facciate.PLASTER}
        for P in parts:
            b = P()
            b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
            b.build(A, Flat())
            assert b.outline().is_valid and set(b.m.parts) | set(b.d.parts) <= known, P.__name__


def test_the_fronts_of_the_palazzo_degli_studi_look_out():
    house = licei_lugano.footprints()["palazzo_degli_studi"]
    fronts = [b for b in (F() for F in liceo_uno.STUDI) if hasattr(b, "push_back") and "Sopra" not in type(b).__name__]
    assert len(fronts) == len(liceo_uno.SIDES) - 1
    for b in fronts:
        m = b.outline().bounds[2] / 2 - 0.1
        assert not house.contains(shapely.Point(b.F.W(m, 0.3, 0)[:2])) and house.contains(shapely.Point(b.F.W(m, -0.3, 0)[:2])), type(b).__name__


def test_the_walls_of_a_volume_lie_on_the_survey_and_meet():
    """Volume walls are DEPTH thick: the outer face stays on the polygon and the corners are closed."""
    kit = liceo_uno.lk
    P = [(0.0, 0.0), (12.0, 0.0), (12.0, 6.0), (0.0, 6.0)]
    M = [case_kit.Mesh(kit.Pen.world) for _ in range(2)]
    kit.Pen(*M, None, Flat()).volume(P, 270.0, 276.0, kit.plain((200, 200, 200)))
    V = np.concatenate(M[0].parts[kit.BOARDS][0])
    assert np.allclose([V[:, 0].min(), V[:, 0].max(), V[:, 1].min(), V[:, 1].max()], [0, 12, 0, 6])
    for c in P:
        assert np.hypot(*(V[:, :2] - c).T).min() < 1e-6


def test_a_wing_has_no_windows_behind_its_neighbour():
    kit = liceo_uno.lk
    tall, low = [(0, 0), (20, 0), (20, 10), (0, 10)], [(0, 10), (20, 10), (20, 20), (0, 20)]
    A = liceo_due.textures()[1]
    seen = []
    pen = kit.Pen(case_kit.Mesh(kit.Pen.world), case_kit.Mesh(kit.Pen.world), A, Flat())
    pen.plan([(tall, 284.0), (low, 279.0)])
    pen.volume(tall, 271.0, 284.0, lambda f: seen.append((tuple(f.m.F.N.round()), kit.bays(f, (200, 200, 200)))))
    z = {n: min(h.bounds[1] for h, _ in holes) for n, holes in seen}
    assert z[(0.0, 1.0)] > 279.0 and z[(0.0, -1.0)] < 275.0


def test_the_schools_are_kept_from_case_auto():
    P = json.load(open(luoghi.PLACES))["places"]
    area = shapely.unary_union([luoghi.outline(p) for p in P if p["kind"] == "lugano"])
    boxes = shapely.unary_union([shapely.box(*b) for b in zone_steps.PLACES["licei_lugano"]])
    for name, q in licei_lugano.footprints().items():
        assert q.difference(area.buffer(0.1)).area < 1.0 and boxes.contains(q), name
