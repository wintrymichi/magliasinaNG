"""The Ticino's zips without dead weight (2026-12-26): the terrain blocks deflated, the shapes' normals rounded and nothing
else of them touched, the slices' far tiles in a zip the players never get."""
import os
import sys
import types
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pack_region  # noqa: E402
import region_base  # noqa: E402
import cdae  # noqa: E402  (pack_region puts the pipeline on the path)


def shape(n=40):
    r = np.random.default_rng(1)
    x, y = np.meshgrid(np.arange(n) * 1.7, np.arange(n) * 1.3)
    P = np.stack([x.ravel(), y.ravel(), r.random(n * n) * 3], 1)
    i = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
    T = np.concatenate([np.stack([i, i + 1, i + n], 1), np.stack([i + 1, i + n + 1, i + n], 1)])
    m = dict(positions=P, tris=T, uvs=P[:, :2] / 7.3)
    return cdae.encode_details([(300, m), (40, dict(m, tris=T[::2]))], ["asphalt"], object_name="road")


def test_only_the_directions_change_and_by_a_hair():
    a = shape()
    b = cdae.round_directions(a)
    assert len(a) == len(b) and a != b and cdae.round_directions(b) == b
    da, db = cdae.decode(a), cdae.decode(b)
    assert {k: v for k, v in da.items() if k != "meshes"} == {k: v for k, v in db.items() if k != "meshes"}
    for p, q in zip(da["meshes"], db["meshes"]):
        assert all(p[k] == q[k] for k in p if k not in ("norms", "tangents"))
        N, M = (np.frombuffer(m["norms"][2], "<f4").reshape(-1, 3).astype(float) for m in (p, q))
        sin = np.linalg.norm(np.cross(N, M), axis=1) / np.linalg.norm(N, axis=1) / np.linalg.norm(M, axis=1)
        assert np.degrees(sin.max()) < 0.013
        A, B = (np.frombuffer(m["tangents"][2], "<f4").reshape(-1, 4) for m in (p, q))
        assert (A[:, 3] == B[:, 3]).all() and abs(A - B).max() <= 2.0 ** -13 + 1e-7


def test_blocks_are_deflated_and_come_back_the_same(tmp_path):
    p = tmp_path / "t_0_0.bin"
    p.write_bytes(np.arange(200000, dtype="<u2").tobytes())
    name = "levels/ticino/blocks/terrain/t_0_0.bin"
    made = pack_region.pack([(str(p), name)], str(tmp_path / "d"), "ticino_ti_0_0")
    made.append(pack_region.pack_fixed([(str(p), name)], str(tmp_path / "d" / "f.zip")))
    for z in made:
        with zipfile.ZipFile(z) as h:
            assert h.getinfo(name).compress_type == zipfile.ZIP_DEFLATED and h.read(name) == p.read_bytes()


def test_rounding_leaves_a_hard_linked_original_and_unknown_shapes(tmp_path):
    a, b, c = (tmp_path / n for n in ("a.cdae", "b.cdae", "c.cdae"))
    a.write_bytes(shape())
    os.link(a, b)
    c.write_bytes(b"not a shape at all")
    assert pack_region.round_shapes([str(b), str(c)]) == 1
    assert a.read_bytes() == shape() and b.read_bytes() == cdae.round_directions(shape())
    assert c.read_bytes() == b"not a shape at all"


def test_the_base_finds_the_far_tiles_of_new_and_old_slices(monkeypatch):
    names = {"ticino_ti_0_0_1.zip": 1, "far_ti_0_0_1.zip": 2, "ticino_ti_1_m1_1.zip": 3, "slice_ti_0_0.log": 4}
    monkeypatch.setattr(region_base, "zipremote", types.SimpleNamespace(assets=lambda tag: names))
    sl = region_base.Slices(tag="x")
    assert dict(sl.ids) == {"ti_0_0": [1], "ti_1_m1": [3]} and dict(sl.far_ids) == {"ti_0_0": [2]}
