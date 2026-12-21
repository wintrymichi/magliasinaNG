"""bng.MeshBuilder.write_dae and the readers of the pipeline's COLLADA (optimize_level.parse,
patch_release.read_dae): positions relative to the origin, texture coordinates, colours, detail levels."""
import re

import numpy as np
import pytest

import bng
import optimize_level


def _quad(x0=0.0, y0=0.0, z=0.0, s=2.0):
    V = np.array([[x0, y0, z], [x0 + s, y0, z], [x0 + s, y0 + s, z], [x0, y0 + s, z]], float)
    return V, np.array([[0, 1, 2], [0, 2, 3]])


def _corners(V, parts, mat):
    """World corners (k, 3, 3) of the triangles of material mat as read back."""
    idx = dict(parts)[mat]
    return V[idx[:, 0]].reshape(-1, 3, 3)


def _write(tmp_path, mb, **kw):
    p = tmp_path / "m.dae"
    mb.write_dae(str(p), **kw)
    return p, p.read_text(encoding="utf-8")


def test_round_trip_positions_origin_and_node(tmp_path):
    V, T = _quad(100.0, 200.0, 5.0)
    mb = bng.MeshBuilder()
    mb.add("mp_road_asphalt", V, tris=T)
    origin = (96.0, 192.0, 1.0)
    p, text = _write(tmp_path, mb, name="road_+01_-02", origin=origin, detail=2)
    Vr, Nr, UVr, Cr, parts, node = optimize_level.parse(text)
    # write_dae subtracts the origin itself: positions are relative to it
    got = _corners(Vr, parts, "mp_road_asphalt") + np.asarray(origin)
    assert got.shape == (2, 3, 3)
    assert np.allclose(np.sort(got.reshape(-1, 3), axis=0), np.sort(V[T].reshape(-1, 3), axis=0), atol=1e-3)
    # the node name ends in _a<detail> and has no other trailing digits (Torque reads them as the LOD size)
    assert node == "road_a2"
    assert re.search(r'<up_axis>Z_UP</up_axis>', text)
    assert Cr is None                                  # all white: no colour source
    assert np.allclose(Nr[:, 2], 1.0)                  # flat quad: normals up


def test_weld_shares_corners(tmp_path):
    V, T = _quad()
    mb = bng.MeshBuilder()
    mb.add("m", V[T].reshape(-1, 3))                   # soup: 6 corners
    _, text = _write(tmp_path, mb)
    Vr, *_ = optimize_level.parse(text)
    assert len(Vr) == 4
    mb = bng.MeshBuilder()
    mb.add("m", V[T].reshape(-1, 3))
    _, text = _write(tmp_path, mb, weld=False)
    assert len(optimize_level.parse(text)[0]) == 6


def test_uvs_far_from_zero_move_by_whole_tiles(tmp_path):
    V, T = _quad()
    uv = np.array([[10.25, -7.5], [10.75, -7.5], [10.75, -7.0], [10.25, -7.0]])
    mb = bng.MeshBuilder()
    mb.add("m", V, tris=T, uvs=uv)
    _, text = _write(tmp_path, mb)
    Vr, Nr, UVr, Cr, parts, node = optimize_level.parse(text)
    idx = dict(parts)["m"]
    # shifted by whole tiles (floor of the mean), so the fraction of every corner is the same and the
    # differences between corners are kept (edifici_veri: take the fraction when looking a uv up)
    got = UVr[idx[:, 2]]
    want = uv[T.ravel()]
    shift = got - want
    assert np.allclose(shift, np.round(shift)) and np.allclose(shift, shift[0])
    assert np.allclose(shift[0], -np.floor(uv.mean(0)))
    assert np.abs(got.mean(0)).max() <= 1.0


def test_uvs_near_zero_kept(tmp_path):
    V, T = _quad()
    uv = np.array([[0.0, 0.0], [1.5, 0.0], [1.5, 1.5], [0.0, 1.5]])
    mb = bng.MeshBuilder()
    mb.add("m", V, tris=T, uvs=uv)
    _, text = _write(tmp_path, mb)
    Vr, Nr, UVr, Cr, parts, node = optimize_level.parse(text)
    assert np.allclose(UVr[dict(parts)["m"][:, 2]], uv[T.ravel()], atol=1e-4)


def test_colours_and_materials(tmp_path):
    V, T = _quad()
    mb = bng.MeshBuilder()
    mb.add("a", V, tris=T, colors=(0.5, 0.25, 0.125, 1.0))
    V2, T2 = _quad(5.0)
    mb.add("b", V2, tris=T2)
    _, text = _write(tmp_path, mb)
    Vr, Nr, UVr, Cr, parts, node = optimize_level.parse(text)
    assert [m for m, _ in parts] == ["a", "b"]
    ia, ib = dict(parts)["a"], dict(parts)["b"]
    assert ia.shape[1] == 4                            # VERTEX NORMAL TEXCOORD COLOR
    assert np.allclose(Cr[ia[:, 3]], [0.5, 0.25, 0.125, 1.0], atol=1e-3)
    assert np.allclose(Cr[ib[:, 3]], 1.0)
    assert np.allclose(Vr[ib[:, 0]][:, 0].min(), 5.0)


def test_numbers_trimmed_without_changing_values(tmp_path):
    V = np.array([[10.0, 0.05, -0.0], [1000.5, 2.25, 3.1], [0.001, 100.0, -12.0]])
    mb = bng.MeshBuilder()
    mb.add("m", V, tris=np.array([[0, 1, 2]]))
    _, text = _write(tmp_path, mb, weld=False)
    pa = re.search(r'id="g-pa" count="9">([^<]*)<', text).group(1)
    assert np.allclose(np.array(pa.split(), float).reshape(-1, 3), V, atol=5e-4)
    assert "10 " in pa + " " and "1000.5" in pa and "0.05" in pa and "100 " in pa + " "
    assert not re.search(r"\.\d*0(\s|$)", pa) and not re.search(r"\.(\s|$)", pa)


def test_lods_are_separate_geometries(tmp_path):
    V, T = _quad()
    hi, lo = bng.MeshBuilder(), bng.MeshBuilder()
    hi.add("m", V, tris=T)
    lo.add("m", V[:3], tris=np.array([[0, 1, 2]]))
    _, text = _write(tmp_path, hi, name="tree", detail=64, lods=[(16, lo)])
    assert text.count("<geometry ") == 2
    assert 'id="g1-pa"' in text and 'name="tree_a16"' in text and 'name="tree_a64"' in text
    Vr, *_, parts, node = optimize_level.parse(text)
    assert node == "tree_a64" and len(Vr) == 4


def test_patch_release_round_trip(tmp_path):
    pr = pytest.importorskip("patch_release")
    V, T = _quad(10.0, 20.0, 3.0)
    mb = bng.MeshBuilder()
    mb.add("mp_road_asphalt", V, tris=T, colors=(0.2, 0.4, 0.6, 1.0))
    p, _ = _write(tmp_path, mb, origin=(8.0, 16.0, 0.0))
    Vr, Nr, Tr, Cr, parts = pr.read_dae(str(p))
    assert np.allclose(_corners(Vr, parts, "mp_road_asphalt").reshape(-1, 3).min(0) + [8, 16, 0], [10, 20, 3])
    # rewrite_dae: moves the world vertices with fn and writes back at the same origin
    pr.rewrite_dae(str(p), "road", (8.0, 16.0, 0.0), lambda W: W + [0, 0, 0.5])
    Vr2, _, _, Cr2, parts2 = pr.read_dae(str(p))
    assert np.allclose(Vr2[:, 2], 3.5)
    assert np.allclose(Cr2[dict(parts2)["mp_road_asphalt"][:, 3]], [0.2, 0.4, 0.6, 1.0], atol=1e-3)


@pytest.mark.xfail(reason="known (CLAUDE.md, road_seams): patch_release.read_dae reads the g-pa array of the first "
                          "geometry but the <triangles> of every geometry, so a DAE with detail levels gives "
                          "triangles that index the wrong vertices. Left as it is on purpose (rewrite_dae writes "
                          "back what read_dae reads).", strict=True)
def test_patch_release_read_dae_with_lods(tmp_path):
    pr = pytest.importorskip("patch_release")
    V, T = _quad()
    hi, lo = bng.MeshBuilder(), bng.MeshBuilder()
    hi.add("m", V, tris=T)
    lo.add("m", V[[0, 2, 3]] + [0, 0, 9.0], tris=np.array([[0, 1, 2]]))
    p, _ = _write(tmp_path, hi, lods=[(16, lo)])
    Vr, Nr, Tr, Cr, parts = pr.read_dae(str(p))
    assert len(parts) == 1                             # only the first detail level's triangles
