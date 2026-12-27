"""cdae.split_oversize: a compiled shape whose mesh got more vertices than the game's 16-bit indices reach."""
import struct

import numpy as np
import pytest

import cdae


def shape(k=60):
    """Two details, three materials; every triangle has its own vertices, so their number is 3 * triangles."""
    r = np.random.default_rng(3)

    def level(n):
        P = r.random((3 * n, 3)) * 50
        return dict(positions=P, tris=np.arange(3 * n).reshape(-1, 3), tri_materials=np.arange(n) % 3,
                    uvs=P[:, :2] / 7, colors=r.integers(0, 255, (3 * n, 4)).astype(np.uint8))
    return cdae.encode_details([(300, level(k)), (40, level(k // 6))], ["a", "b", "c"], object_name="haus")


def faces(d, level):
    """{(material, bytes of the corners)} of one detail over all objects."""
    out = []
    for ob in np.frombuffer(d["objects"][2], "<i4").reshape(-1, 6):
        m = d["meshes"][ob[2] + level]
        if m["type"] == 4:
            continue
        a = cdae.mesh_arrays(m)
        C = np.frombuffer(m["colors"][2], np.uint8).reshape(-1, 4)
        for s, c, f in a["primitives"]:
            for t in a["indices"][s:s + c].reshape(-1, 3):
                out.append((int(f), *(a[k][t].tobytes() for k in ("verts", "tverts", "norms", "tangents")), C[t].tobytes()))
    return sorted(out)


def test_every_face_stays_and_every_mesh_fits(monkeypatch):
    old = shape()
    a, b = cdae.decode(old), cdae.decode(old)
    monkeypatch.setattr(cdae, "MAX_MESH_VERTS", 50)
    monkeypatch.setattr(cdae.split_tris, "__defaults__", (50,))
    assert cdae.oversize(b)
    b = cdae.decode(cdae.encode_raw(cdae.split_oversize(b)))
    assert not cdae.oversize(b)
    assert faces(a, 0) == faces(b, 0) and faces(a, 1) == faces(b, 1) and len(faces(b, 0)) == 60
    O = np.frombuffer(b["objects"][2], "<i4").reshape(-1, 6)
    assert len(O) == 4 and O[:, 4].tolist() == [1, 2, 3, -1] and len(set(O[:, 0].tolist())) == 4
    assert struct.unpack("<i", b["subShapeNumObjects"][2]) == (4,) and b["objectStates"][0] == 4
    assert b["details"] == a["details"] and [m["name"] for m in b["materials"]] == ["a", "b", "c"]
    assert b["header"]["objectNames"] == [b["names"][i] for i in O[:, 0]]
    assert sum(len(cdae.mesh_arrays(m)["indices"]) for m in cdae.finest_meshes(b)) == 180


def test_a_shape_that_fits_stays_as_it_is():
    old = shape()
    assert cdae.encode_raw(cdae.split_oversize(cdae.decode(old))) == old


def test_the_split_is_laid_out_as_encode_details_does(monkeypatch):
    whole = cdae.decode(shape())
    monkeypatch.setattr(cdae, "MAX_MESH_VERTS", 50)
    monkeypatch.setattr(cdae.split_tris, "__defaults__", (50,))
    want = cdae.decode(shape())
    got = cdae.split_oversize(whole)
    assert want["objects"][0] == got["objects"][0]
    for k in ("nodes", "subShapeFirstObject", "subShapeNumObjects", "objectStates"):
        assert want[k] == got[k]
    assert pytest.approx(want["bounds"]) == got["bounds"]
