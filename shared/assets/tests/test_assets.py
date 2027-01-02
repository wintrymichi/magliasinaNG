"""The licence check on a small fake package, the asset map against its files and writers (python -m pytest shared/assets/tests)."""
import collections
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import check  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16
FREE = {"licence": "CC BY-NC 4.0", "source": "shared/assets/make.py"}
# pictures the writers of the cleared textures read, all looked at: the pipeline's own textures, the arms of Neggio (public domain) and
# swisstopo's orthophoto on the rock of Foroglio and Lavertezzo
READS = {"bld_textures.py": 1, "cartelloni.py": 2, "case_auto.py": 1, "dirt_roads.py": 1, "edifici_veri.py": 2, "foroglio_cascata.py": 2, "foroglio_dati.py": 1,
         "golf_club.py": 1, "house_looks.py": 2, "house_photos.py": 2, "lavertezzo_dati.py": 1, "lavertezzo_gola.py": 2,
         "neggio_municipio.py": 2, "ospedale_malcantonese.py": 1, "perf_far.py": 2, "sign_names.py": 2, "steep_skin.py": 1, "surface_textures.py": 1,
         "wall_looks.py": 1}          # its own drawn layers, godot/game/textures/walls.png


def tdm(material):
    h = json.dumps({"lods": [{"end_m": 0, "surfaces": [{"material": material}]}]}).encode()
    h += b" " * (-len(h) % 4)
    return b"TDM1" + len(h).to_bytes(4, "little") + h


@pytest.fixture
def amap():
    return {"materials": {"mp_road_asphalt": {"albedo": "textures/asphalt_albedo.png", **FREE}},
            "textures": {"/levels/ticino/art/shapes/walls/t_wall_gneiss*": dict(FREE)},
            "shapes": {"tree_oak": {"mesh": "meshes/tree_oak.tdm", **FREE}}}


@pytest.fixture
def pack(tmp_path):
    def put(name, data):
        p = tmp_path / name
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    put("manifest.json", {"format": 1})
    put("materials.json", {"road": {"albedo": "textures/road.png", **FREE}, "wall": {"albedo": "textures/wall.png", **FREE}})
    put("origins.json", {"textures/road.png": "textures/asphalt_albedo.png", "textures/wall.png": "/levels/ticino/art/shapes/walls/t_wall_gneiss_b.png",
                         "mesh/oak.tdm": "meshes/tree_oak.tdm", "mesh/house.tdm": "/levels/ticino/art/shapes/buildings/b_1.cdae"})
    put("textures/road.png", PNG)
    put("textures/wall.png", PNG)
    put("mesh/oak.tdm", tdm("road"))
    put("mesh/house.tdm", tdm("wall"))
    put("tiles/12_8.json", {"objects": [{"id": "a", "mesh": "house"}]})
    put("terrain/12_8.bin", b"\0")
    put("col/c_1_-2.bin", b"TCC2")
    return tmp_path, put


def errors(pack, amap):
    return "\n".join(check.check_package(str(pack[0]), amap))


def test_clean_package(pack, amap):
    assert errors(pack, amap) == ""


@pytest.mark.parametrize("name, origin, word", [
    ("textures/road.png", "/levels/italy/art/road/t_asphalt_b.color.png", "file of the game"),
    ("textures/road.png", "/assets/materials/asphalt/t_asphalt_b.color.png", "file of the game"),
    ("textures/road.png", "/levels/ticino/art/shapes/props/t_copied_b.png", "not cleared"),
    ("textures/road.png", None, "unknown origin"),
    ("textures/road.png", "found on a disk", "unknown origin"),
    ("textures/road.png", "/levels/ticino/../italy/art/t.png", "unknown origin"),
    ("mesh/oak.tdm", "/levels/italy/art/shapes/trees/oak.dae", "file of the game"),
    ("mesh/oak.tdm", "/art/shapes/objects/s_trashbag_pile_01.dae", "file of the game"),
    ("mesh/oak.tdm", None, "unknown origin")])
def test_origin(pack, amap, name, origin, word):
    o = json.loads((pack[0] / "origins.json").read_text())
    o.pop(name)
    pack[1]("origins.json", {**o, **({name: origin} if origin else {})})
    assert name in errors(pack, amap) and word in errors(pack, amap)


@pytest.mark.parametrize("name", ["textures/t_asphalt_b.dds", "mesh/oak.cdae", "oak.dae", "art/road/x.png", "textures/a/b.png"])
def test_foreign_files(pack, amap, name):
    (pack[0] / name).parent.mkdir(parents=True, exist_ok=True)
    (pack[0] / name).write_bytes(PNG)
    assert f"{name}: does not belong" in errors(pack, amap)


def test_materials_need_licence_and_source(pack, amap):
    pack[1]("materials.json", {"road": {"albedo": "textures/road.png", "licence": "?", "source": "/levels/italy/x.png"}, "wall": {"albedo": "textures/wall.png"}})
    e = errors(pack, amap)
    assert "material road: licence '?'" in e and "material road: source in the game" in e and "material wall: no source" in e


def test_other_faults(pack, amap):
    pack[1]("textures/road.png", b"DDS " + b"\0" * 20)
    pack[1]("mesh/oak.tdm", tdm("unlisted"))
    pack[1]("tiles/12_8.json", {"objects": [{"mesh": "/levels/italy/art/shapes/x.dae"}]})
    e = errors(pack, amap)
    assert "not the picture" in e and "material unlisted" in e and "tiles/12_8.json: names a file of the game" in e
    os.remove(pack[0] / "origins.json")
    assert "origins.json: missing" in errors(pack, amap)


def test_repo_files_need_credits():
    files = ["godot/game/icon.png", "godot/game/main.gd", "godot/game/fonts/Inter.ttf", "beamng/x.png"]
    assert check.check_repo(files, "| `godot/game/icon.png` | us |") == ["godot/game/fonts/Inter.ttf: not in godot/CREDITS.md"]


def test_the_real_map():
    amap = check.load(check.MAP)
    assert check.check_map(amap) == []
    for v in amap["textures"].values():
        assert os.path.isfile(os.path.join(check.REPO, re.split("[;:]", v["source"])[0])), v
    pytest.importorskip("scipy")
    pytest.importorskip("pyproj")
    import make
    drawn = {f"meshes/{n}.tdm" for n in make.shapes()}
    drawn |= {f"textures/{n}_{k}.png" for n in make.TEXTURES for k in ("albedo", "normal", "orm")}
    missing = check.map_files(amap) - drawn
    assert not {m for m in missing if not m.startswith("https://")}
    for name in ("free_bark_oak", "free_leaf_oak", "free_rock", "free_prop", "free_metal", "ter_grass"):
        assert name in amap["materials"]


def test_cc0_files_are_known():
    """Every photo of make.py is in cc0.json with its hash and in the credits; the map names the asset it comes from."""
    pytest.importorskip("scipy")
    pytest.importorskip("pyproj")
    import make
    with open(check.CREDITS, encoding="utf-8") as f:
        credits = f.read()
    assert {v[0] for v in make.PHOTOS.values()} == set(make.CC0)
    for v in make.CC0.values():
        assert re.fullmatch(r"[0-9a-f]{64}", v["sha256"]) and v["licence"] == "CC0-1.0" and v["author"] and v["source"] in credits
    for m in check.load(check.MAP)["materials"].values():
        name = re.sub(r"^textures/|_albedo\.png$", "", m.get("albedo") or "")
        if name in make.PHOTOS:
            assert m["source"].startswith(make.CC0[make.PHOTOS[name][0]]["source"])


def test_fetch_stays_on_its_hosts():
    import fetch
    assert fetch.allowed("https://dl.polyhaven.org/file/x.jpg") and fetch.allowed("https://ambientcg.com/get?file=x.zip")
    for u in ("http://polyhaven.com/x", "https://polyhaven.com.evil.net/x", "https://evilpolyhaven.com/x", "file:///etc/passwd"):
        assert not fetch.allowed(u)


def test_writers_of_cleared_textures_read_no_new_picture():
    """A writer that starts to open a picture must be looked at again before its textures go into the Godot package."""
    found = collections.Counter()
    for f in {re.split("[;:]", v["source"])[0] for v in check.load(check.MAP)["textures"].values()}:
        with open(os.path.join(check.REPO, f), encoding="utf-8") as h:
            n = len(re.findall(r"Image\.open\(|imread\(|urlopen\(", h.read()))
        if n:
            found[os.path.basename(f)] = n
    assert dict(found) == READS


def test_tdm_of_the_makers(tmp_path):
    """Size of the original, clockwise triangles seen from outside, normals and offsets as godot/FORMAT.md says."""
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("pyproj")
    import make
    make.one((str(tmp_path), "mesh", "italy_rockface_small_1"))
    b = (tmp_path / "meshes" / "italy_rockface_small_1.tdm").read_bytes()
    n = int.from_bytes(b[4:8], "little")
    s, d = json.loads(b[8:8 + n])["lods"][0]["surfaces"][0], b[8 + n:]
    assert (8 + n) % 4 == 0
    P = np.frombuffer(d, "<f4", s["verts"] * 3, s["pos"]).reshape(-1, 3)
    T = np.frombuffer(d, "<f4", s["verts"] * 3, s["normal"]).reshape(-1, 3)
    t = P[np.frombuffer(d, "<u4", s["indices"], s["index"]).reshape(-1, 3)]
    lo, hi = np.array(make.rf.MODELS["italy_rockface_small_1"][:2], float)
    assert np.allclose(np.ptp(P, 0), (hi - lo)[[0, 2, 1]], atol=0.01)
    vol = np.einsum("ij,ij->i", np.cross(t[:, 0] - P.mean(0), t[:, 1] - P.mean(0)), t[:, 2] - P.mean(0)).sum()
    assert vol < 0 and np.allclose(np.linalg.norm(T, axis=1), 1, atol=0.01)
