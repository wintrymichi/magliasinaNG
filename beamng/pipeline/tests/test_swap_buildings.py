"""swap_buildings: what a hand-made step does to the stand-in of a compiled shape is done to the shape itself.

    python tests/test_swap_buildings.py        (or pytest)
"""
import json
import os
import re
import sys
import zipfile

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAGLIASO_ROOT", HERE)
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "swap")]
import cdae  # noqa: E402
import read_list  # noqa: E402
import rezip  # noqa: E402
import swap_buildings as sb  # noqa: E402

LV = f"levels/{sb.LEVEL_NAME}"


def _walls(xs, roof=False):
    """A wall 4 x 3 m on each plane x (two triangles), with a roof triangle over it."""
    P, T, M = [], [], []
    for x in xs:
        k = len(P)
        P += [(x, 0, 0), (x, 4, 0), (x, 4, 3), (x, 0, 3)]
        T += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
        M += [0, 0]
        if roof:
            P += [(x, 0, 3), (x + 1, 0, 3), (x, 4, 3)]
            T.append([k + 4, k + 5, k + 6]), M.append(1)
    n = len(P)
    return dict(positions=np.array(P, float), tris=np.array(T), tri_materials=np.array(M), normals=np.tile([1.0, 0, 0], (n, 1)),
                uvs=np.zeros((n, 2)), colors=np.full((n, 4), 255, np.uint8))


def _shape(xs, mats=("bld_plaster", "bld_roof_flat")):
    return cdae.decode(cdae.encode_details([(350, _walls(xs, True)), (70, _walls(xs, True))], list(mats)))


def _faces(d, level):
    V, _, T, M, _ = sb.corners(d, sb.level_meshes(d)[level])
    return V[T], M


def test_nothing_done_nothing_changed():
    d = _shape([0, 10])
    assert sb.carry_over(d, sb.stand_in(d))[:2] == (0, 0)
    assert cdae.encode_raw(d) == cdae.encode_raw(_shape([0, 10]))


def _cut(text, gid, mat, keep):
    """The step: of the triangles of mat in geometry gid only those that keep(first corner) wants."""
    g = re.search(rf'<geometry id="{gid}".*?</geometry>', text, re.S).group(0)
    V, _ = sb.read_back(text, gid)

    def tri(m):
        idx = np.array(m.group(2).split(), int).reshape(-1, 3, 3)
        idx = idx[[keep(V[t[0, 0]]) for t in idx]]
        return re.sub(r'count="\d+"', f'count="{len(idx)}"', m.group(1)) + " ".join(map(str, idx.ravel())) + m.group(3)
    return text.replace(g, re.sub(rf'(<triangles material="{mat}-mat".*?<p>)([^<]*)(</p>)', tri, g, flags=re.S))


def test_walls_taken_out_of_every_detail():
    d = _shape([0, 10])
    text = sb.stand_in(d)
    for gid in ("g", "g1"):
        text = _cut(text, gid, "bld_plaster", lambda v: v[0] > 5)
    n, moved, (gone, kept) = sb.carry_over(d, text)
    assert (n, moved, len(gone), len(kept)) == (4, 0, 2, 4)
    for lod in (0, 1):
        F, M = _faces(cdae.decode(cdae.encode_raw(d)), lod)
        assert len(F) == 4 and (F[M == 0][:, :, 0] == 10).all() and (M == 1).sum() == 2


def test_walls_taken_out_of_a_collision_shape():
    """x_col has no drawn detail: its walls must be in the geometry the steps read, or the old house stays, unseen."""
    w = _walls([0, 10])
    P, T = w["positions"], w["tris"]
    d = cdae.decode(cdae.encode(P, T, material="bld_openings", collision_only=True))
    first, rest = sb.level_meshes(d)
    assert first and not rest
    text = _cut(sb.stand_in(d), "g", "bld_openings", lambda v: v[0] > 5)
    assert sb.carry_over(d, text)[0] == 2 and set(sb.corners(d, first)[0][sb.corners(d, first)[2]][..., 0].ravel()) == {10.0}


def test_moved_vertices_move_in_every_detail():
    d = _shape([0, 10])
    text = sb.stand_in(d)
    a = re.search(r'<float_array id="g-pa"[^>]*>([^<]*)<', text).group(1)
    V = np.array(a.split(), float).reshape(-1, 3)
    V[V[:, 0] == 10] += (0, 0, 0.5)
    n, moved, _ = sb.carry_over(d, text.replace(a, " ".join("%.4f" % v for v in V.ravel()), 1))
    assert n == 0 and moved > 0
    for lod in (0, 1):
        F, _ = _faces(d, lod)
        assert F[F[:, :, 0].min(1) >= 10][:, :, 2].min() == pytest.approx(0.5)
        assert F[F[:, :, 0].max(1) <= 1][:, :, 2].min() == 0


def test_a_shape_gone_whole_and_one_written_anew():
    d = _shape([0])
    assert sb.carry_over(d, sb.MARK)[0] == 6 and sb.empty(d)
    with pytest.raises(sb.SwapError):
        sb.carry_over(_shape([0]), "<COLLADA/>")


def test_far_roofs_are_roofs():
    """perf_far joins roofs and walls into one material: a step that keeps bld_roof* must still see the roofs."""
    d = _shape([0, 10], ("mp_far_blur__103dd8fc", "mp_far_blur__103dd8fc"))
    _, tris = sb.read_back(sb.stand_in(d), "g")
    assert {k: len(t) for k, t in tris.items()} == {sb.FAR: 4, sb.FAR_ROOF: 2}
    assert sb.carry_over(d, _cut(sb.stand_in(d), "g", sb.FAR, lambda v: v[0] > 5))[0] == 2


def _write(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(obj if isinstance(obj, bytes) else json.dumps(obj).encode())


class _Level:
    def __init__(self, root, at):
        self.root, self.lv, self.at = str(root), f"{root}/{LV}", at


def test_undress(tmp_path):
    """The dressing of the wall that went goes, that of the next house stays; a shape left with nothing leaves the lists."""
    at = {}
    for name, xs in (("a", [0.1, 10.1]), ("b", [0.1])):
        p = f"{tmp_path}/{LV}/art/shapes/buildings/case_auto/{name}.cdae"
        _write(p, cdae.encode_raw(_shape(xs)))
        at[p] = np.zeros(3)
    ref = f"/{LV}/art/shapes/buildings/case_auto/%s.cdae"
    _write(f"{tmp_path}/{LV}/stream/t_0_0.json", [{"n": "x", "s": ref % "a"}, {"n": "y", "s": [ref % "b"]}])
    _write(f"{tmp_path}/{LV}/stream/index.json", {"objects": 2, "tiles": {"0_0": 2}})
    F, M = _faces(_shape([0, 10]), 0)
    F = F[M == 0]
    out = sb.undress(_Level(tmp_path, at), F[F[:, 0, 0] == 0], F[F[:, 0, 0] == 10])
    assert sorted(os.path.basename(k) for k in out) == ["a.cdae", "b.cdae"]
    left, _ = _faces(cdae.read(list(at)[0]), 0)
    assert len(left) and left[:, :, 0].min() > 9
    assert not os.path.exists(list(at)[1])
    assert [e["n"] for e in json.load(open(f"{tmp_path}/{LV}/stream/t_0_0.json"))] == ["x"]
    assert json.load(open(f"{tmp_path}/{LV}/stream/index.json")) == {"objects": 1, "tiles": {"0_0": 1}}


def test_take_out_keeps_the_pictures_others_show(tmp_path):
    lv = f"{tmp_path}/{LV}"
    _write(f"{lv}/art/shapes/bar/bar.cdae", cdae.encode_raw(_shape([0], ("bar_wall", "bar_roof"))))
    _write(f"{lv}/art/shapes/bar/bar.materials.json", {"bar_wall": {}, "bar_roof": {}})
    for t in ("t_a.png", "t_b.data.png"):
        _write(f"{lv}/art/shapes/bar/{t}", b"x")
    _write(f"{lv}/art/shapes/shop/shop.materials.json", {"shop": {"m": f"/{LV}/art/shapes/bar/t_b.data.png"}})
    _write(f"{lv}/main/MissionGroup/props/bar/items.level.json", b"")
    _write(f"{lv}/main/MissionGroup/props/items.level.json", b'{"name":"bar"}\n{"name":"shop"}\n')
    sb.take_out(lv, "bar")
    assert os.listdir(f"{lv}/art/shapes/bar") == ["t_b_old.data.png"]
    assert "bar/t_b_old.data.png" in open(f"{lv}/art/shapes/shop/shop.materials.json").read()
    assert [o["name"] for o in sb.rows_of(f"{lv}/main/MissionGroup/props/items.level.json")] == ["shop"]
    with pytest.raises(sb.SwapError):
        sb.take_out(lv, "bar")


def test_petrol_stations_once(tmp_path):
    f = f"{tmp_path}/facilities.sites.json"
    _write(f, {"zones": [{"name": "a"}, {"name": "b", "z": 1}]})
    was = sb._facilities(str(tmp_path))
    _write(f, {"zones": [{"name": "a"}, {"name": "b", "z": 1}, {"name": "b", "z": 2}]})
    sb.one_each(str(tmp_path), was)
    assert json.load(open(f))["zones"] == [{"name": "a"}, {"name": "b", "z": 2}]


def test_list():
    assert read_list.read("# x\nti_m1_0 steps=a,b redo=c\nmalcantone steps=d # y\n") == [
        {"name": "ti_m1_0", "steps": "a b", "redo": "c"}, {"name": "malcantone", "steps": "d", "redo": ""}]
    for bad in ("", "ti_1_0", "ti_1_0 steps=a;rm", "lugano steps=a", "ti_1_0 steps=a\nti_1_0 steps=b", "ti_1_0 steps=a b"):
        with pytest.raises(ValueError):
            read_list.read(bad)


def test_newer_swap_wins(monkeypatch, tmp_path):
    """The joined level takes a swapped zone while it is newer than the full build, with all its parts and no old ones."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "ticino"))
    import region_plan as rp
    rel = {"v38": {"ti_1_0.zip": 10, "ti_1_0_part2.zip": 11, "ti_1_2.zip": 50}, "v37": {"ti_1_0.zip": 5, "ti_0_0.zip": 6},
           rp.SWAP: {"ti_1_0.zip": 20, "ti_1_2.zip": 40, "swap_ti_1_0.json": 21}}
    monkeypatch.setattr(rp.zipremote, "assets", lambda tag: rel[tag])
    monkeypatch.setattr(rp, "SWAP_OFF", str(tmp_path / "off.txt"))
    assert rp.zone_assets(["v38", "v37"]) == {"ti_1_0.zip": 20, "ti_1_2.zip": 50, "ti_0_0.zip": 6}
    (tmp_path / "off.txt").write_text("a version under test")
    assert rp.zone_assets(["v38"]) == rel["v38"]


def test_rezip(tmp_path):
    for n in ("levels/a", "levels/b", "levels/c"):
        _write(f"{tmp_path}/u/{n}", b"old")
    z = f"{tmp_path}/x.zip"
    with zipfile.ZipFile(z, "w") as h:
        for n in "abc":
            h.write(f"{tmp_path}/u/levels/{n}", f"levels/{n}")
    _write(f"{tmp_path}/mark", b"")
    t = os.path.getmtime(f"{tmp_path}/mark")
    os.remove(f"{tmp_path}/u/levels/c")
    for n in "bd":
        _write(f"{tmp_path}/u/levels/{n}", b"new one")
        os.utime(f"{tmp_path}/u/levels/{n}", (t + 5, t + 5))
    os.utime(f"{tmp_path}/u/levels/a", (t - 5, t - 5))
    assert rezip.rezip(f"{tmp_path}/u", f"{tmp_path}/mark", [z]) == [(2, 1)]
    with zipfile.ZipFile(z) as h:
        assert {n: h.read(n) for n in h.namelist()} == {"levels/a": b"old", "levels/b": b"new one", "levels/d": b"new one"}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))


def test_report_without_a_hand_made_step(tmp_path, monkeypatch):
    """The workflow uploads the report: it is there for a zone with entrance_signs alone too (run 52163235237)."""
    monkeypatch.setattr(sb, "entrance_signs", lambda root, report=None: None)
    monkeypatch.setattr(sb, "fit_meshes", lambda root: None)
    sb.main([str(tmp_path), "--steps", "entrance_signs", "--report", str(tmp_path / "swap.json")])
    assert (tmp_path / "swap.json").read_text().count("entrance_signs") == 1


def test_new_houses_once(tmp_path, monkeypatch):
    """house_looks changes the houses a second time on a level that has it: the swap stops there."""
    import house_looks as hl
    monkeypatch.setattr(sb, "ZONE", "ti_9_9")
    folder = os.path.join(tmp_path, "levels", sb.LEVEL_NAME, *hl.D.split("/"))
    os.makedirs(folder)
    with open(os.path.join(folder, "version.json"), "w") as f:
        f.write('{"house_looks": %d}' % hl.VERSION)
    with pytest.raises(sb.SwapError):
        sb.house_looks(str(tmp_path))


def test_all_lines_are_whole():
    rows = read_list.read(open(os.path.join(HERE, "..", "..", "swap", "all_lines.txt"), encoding="utf-8").read())
    for r in rows:
        s = r["steps"].split()
        assert ("house_looks" in s) == (r["name"] != "malcantone"), r["name"]
        assert r["name"] == "malcantone" or [n for n in s if n not in ("grancia_portale", "traffic_lights")][-10:] == [
            "street_ground", "piazze", "stone_kerbs", "walk_slabs", "lawn_kerbs", "sett_edges", "street_order", "shop_pictures", "wall_looks", "road_lamps"] and "sign_names" in s, r["name"]


def test_a_step_apart_writes_its_files_and_its_failure_stops_the_swap(tmp_path):
    sb.apart(lambda f: f.write_text("done"), tmp_path / "a")
    assert (tmp_path / "a").read_text() == "done"
    with pytest.raises(sb.SwapError):
        sb.apart(lambda: 1 / 0)
