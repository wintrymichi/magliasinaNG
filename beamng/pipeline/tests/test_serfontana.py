"""serfontana.py and its parts: the shopping centre of Morbio Inferiore with its car parks (Ticino zone ti_1_m2)."""
import json
import math
import pathlib

import case_kit
import luoghi
import numpy as np
import pytest
import serfontana
import serfontana_centro as centro
import serfontana_kit as sf
import serfontana_piazzale as piazzale
import serfontana_silo as silo
import shapely
import zone_steps

MODULES = serfontana.parts()
YARD = 253.0                                        # the flat ground of these tests, under every floor of the centre


@pytest.fixture(scope="module")
def drawn():
    """{part: (its files, {building: (materials, [triangles])})} on flat ground."""
    out, keep, before = {}, piazzale.Ground, sf.GROUND[0]
    piazzale.Ground, sf.GROUND[0] = lambda *a: lambda x, y: YARD, lambda x, y: YARD
    try:
        for name, mod in MODULES.items():
            files, A = mod.textures()
            L = {}
            for q in mod.BUILDINGS:
                b = sf.edificio(*q[:5], F=q[5] if len(q) > 5 else sf.PIANTA)()
                b.m, b.d = case_kit.Mesh(b.F), case_kit.Mesh(b.F)
                b.build(A, lambda x, y: YARD)
                T = [np.asarray(p[0], float).reshape(-1, 3, 3) for M in (b.m, b.d) for p in M.parts.values()]
                L[q[0]] = set(b.m.parts) | set(b.d.parts), np.concatenate(T) if T else np.zeros((0, 3, 3))
            out[name] = files, L
    finally:
        piazzale.Ground, sf.GROUND[0] = keep, before
    return out


def test_nothing_elsewhere(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(serfontana.luoghi, "places", lambda kind=None: [])
    assert serfontana.serfontana_step(str(tmp_path)) == 0 and not list(tmp_path.iterdir())
    assert "nothing done" in capsys.readouterr().out


@pytest.mark.parametrize("name", MODULES)
def test_every_part_builds_with_its_textures(name, drawn):
    files, L = drawn[name]
    known = {m["name"].replace("mp_g_", "mp_kit_") for m in sf.materials("serfontana_centro" if name == "centro" else "g", "art/shapes/g")}
    known |= {m.replace("mp_serfontana_centro_", "mp_kit_") for m in known}
    for b, (mats, T) in L.items():
        used = {m for m in mats if m.startswith("mp_kit_")}
        assert used <= known, (b, used - known)
        assert np.isfinite(T).all(), b
    if name == "centro":                            # the climbers and their net are drawn only where their pictures are
        assert {"rampi", "rete"} <= {k.split("/")[-1].split(".")[0] for k in files}


def test_the_places_file_holds_the_footprints():
    P = json.load(open(luoghi.PLACES, encoding="utf-8"))["places"]
    there = shapely.union_all([shapely.Polygon(q) for p in P if p["kind"] == "serfontana" for q in (p["poly"], *p.get("more", []))])
    want = shapely.union_all(serfontana.footprints())
    assert want.difference(there.buffer(0.1)).area < 1.0
    assert shapely.box(*zone_steps.PLACES["serfontana"][0]).contains(want)


def _across(T, p, q, z0, z1):
    """Does an upright face of the triangles T stand in the way from p to q, between the heights z0 and z1?"""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T = T[(np.abs(n[:, 2]) < 0.5 * np.linalg.norm(n, axis=1)) & (T[..., 2].max(1) > z0) & (T[..., 2].min(1) < z1)]
    L = [shapely.LineString(t[[0, 1, 2, 0], :2]) for t in T]
    return [i for i, g in enumerate(L) if g.distance(shapely.LineString([p, q])) < 0.02]


def test_a_car_gets_from_the_ramp_onto_the_roof(drawn):
    """The gap in the red wall is as wide as the ramp: no parapet across either lane, and no hole between ramp and roof."""
    T = np.concatenate([t for _, t in drawn["centro"][1].values()])
    a, b = (np.array(p[:2]) for p in centro.RAMPA[:2])
    t = (b - a) / math.dist(a, b)
    n = np.array([t[1], -t[0]])
    flat = [shapely.Polygon(q[:, :2]) for q in T if q[:, 2].min() > centro.TETTO - 0.35 and q[:, 2].max() < centro.TETTO + 0.1]
    floor = shapely.union_all([g.buffer(0.02) for g in flat if g.area > 1e-4])
    for lane in (-3.2, -2.0, -0.9, 0.9, 2.0, 3.2):
        p, q = (np.array(sf.PIANTA.W(*(a + n * lane + t * s), 0)[:2]) for s in (-3.0, 2.5))
        assert not _across(T, p, q, centro.TETTO + 0.15, centro.TETTO + 1.4), lane
        assert floor.covers(shapely.LineString([p, q])), lane


def test_the_blocks_on_the_roof_are_closed(drawn):
    """Every side of every block has a wall half a metre under its top: one that ran along the outer wall of the hall was left open."""
    T = np.concatenate([t for _, t in drawn["centro"][1].values()])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    T = T[np.abs(n[:, 2]) < 0.1 * np.linalg.norm(n, axis=1)]
    for q, top in (centro.NORD, centro.MEZZO, centro.EST, centro.SCALA, centro.CASOTTO):
        near = T[(T[..., 2].min(1) <= top - 0.5) & (T[..., 2].max(1) >= top - 0.5)]
        walls = shapely.union_all([shapely.LineString(t[[0, 1, 2], :2]) for t in near])
        for e in centro.sides(q):
            assert walls.distance(shapely.Point(sf.PIANTA.W(*((e.a + e.b) / 2), 0)[:2])) < 0.7, (top, e.a, e.b)


def test_the_floors_of_the_car_park_leave_room():
    """A storey less its slab is over the 2 m the signs allow, and the spirals climb no more than 16 %, measured in the middle."""
    assert silo.STOREY - silo.SOLAIO > 2.3
    r = (silo.R0 + silo.R1) / 2
    for f in (silo.livello_sud, silo.livello_nord):
        A = np.arange(-720.0, 1080.0, 5.0)
        v = np.array([f(x) for x in A])
        assert 0 < np.abs(np.diff(v)).max() * silo.STOREY / (math.radians(5.0) * r) < 0.16


def test_no_real_name_on_the_signs():
    """michi: company names are always parodies."""
    here = pathlib.Path(serfontana.__file__).parent
    text = "".join((here / f"serfontana_{k}.py").read_text(encoding="utf-8") for k in ("centro", "piazzale", "silo", "kit")).upper()
    for name in ("BERSHKA", "MIGROS", "H&M", "COOP\"", "PULL&BEAR", "C&A", "UBS\"", "TIGOTA\"", "FUST\"", "DOSENBACH", "INTERDISCOUNT", "TESLA", "MANOR", "SERFONTANA\""):
        assert name not in text, name
