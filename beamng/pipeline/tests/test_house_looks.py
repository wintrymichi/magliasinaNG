"""house_looks.py: photo surfaces, calmer colours and the material names other parts of the map look for."""
import os
import sys
import uuid

import numpy as np

import cdae
import house_looks as hl
import house_photos

sys.path.append(os.path.join(os.path.dirname(hl.__file__), "..", "ticino"))


def sat(c):
    return (c.max(1) - c.min(1)) / c.max(1)


def test_calm_leaves_whites_and_tames_neon():
    quiet = np.array([[0.95, 0.94, 0.90], [0.80, 0.80, 0.80], [0.90, 0.85, 0.74]])
    assert np.allclose(hl.calm(quiet), quiet, atol=0.01)
    neon = np.array([[0.90, 0.36, 0.10], [0.95, 0.65, 0.10], [0.90, 0.45, 0.50]])
    out = hl.calm(neon)
    assert (sat(out) < 0.43).all() and (sat(out) < sat(neon)).all()
    assert (np.argsort(out, 1) == np.argsort(neon, 1)).all()               # the hue stays


def test_calm_keeps_the_shading_of_a_wall():
    c = np.array([[0.90, 0.36, 0.10]])
    k = hl.calm(c * 0.7) / hl.calm(c)
    assert np.allclose(k, 0.7, atol=0.02)


def test_materials_are_the_same_in_every_zone():
    m = hl.materials()
    names = [x["name"] for x in m]
    assert len(set(names)) == len(names) and all(n.startswith("bld_") for n in names)       # zone_names leaves bld_ alone
    assert [x["persistentId"] for x in m] == [x["persistentId"] for x in hl.materials()]
    assert all(str(uuid.UUID(x["persistentId"])) == x["persistentId"] for x in m)


def test_far_houses_know_the_new_surfaces():
    import farbld
    for tex, mat in hl.SURFACES.items():
        if tex == "wood":
            continue
        assert farbld.ROOF.match(mat) or farbld.WALL.match(mat), mat
        assert farbld.TEX_MEAN[mat] == house_photos.MEANS[tex.split("_")[0]]


def test_every_picture_is_in_the_repository():
    for tex in hl.SURFACES:
        for end in ("b", "nm", "r"):
            assert os.path.isfile(os.path.join(hl.PHOTOS, f"t_casa_{tex}_{end}.jpg"))
    assert set(house_photos.SOURCES) == set(hl.SURFACES)


def test_a_level_that_has_it_is_left_alone(tmp_path):
    os.makedirs(os.path.join(tmp_path, "levels", hl.LEVEL_NAME, *hl.D.split("/")))
    assert hl.house_looks_step(str(tmp_path)) == 0


def test_every_piece_carries_the_mark_of_its_house():
    square = [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    all_q = hl.Quads()
    for mark, z in (((70.25, 40.5), 0.0), ((90.0, 10.0), 5.0)):
        q = hl.Quads(mark)
        q.add("m", np.array(square) + [mark[0], mark[1], z], uv)
        all_q.merge(q)
    d = cdae.decode(cdae.encode_details([(50, all_q.arrays(np.array([64.0, 64.0, 0.0]), ["m"]))], ["m"]))
    a = cdae.mesh_arrays(cdae.finest_meshes(d)[0])
    low = a["verts"][:, 2] < 2
    assert np.allclose(a["tverts2"][low], (6.25, -23.5)) and np.allclose(a["tverts2"][~low], (26.0, -54.0))


def test_frames_go_on_a_white_spot_of_the_atlas():
    q = hl.Quads((1.0, 2.0))
    q.add(hl.TRIM, [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    near = hl.framed(q)
    (P, uv, c, mark), = near.q[hl.ATLAS]
    assert list(near.q) == [hl.ATLAS] and uv.max() < 0.01 and mark == (1.0, 2.0) and hl.TRIM in q.q
