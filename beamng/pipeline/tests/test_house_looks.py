"""house_looks.py: photo surfaces, calmer colours and the material names other parts of the map look for."""
import os
import sys
import uuid

import numpy as np

import undressed

import cdae
import house_looks as hl
import house_parts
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
    folder = os.path.join(tmp_path, "levels", hl.LEVEL_NAME, *hl.D.split("/"))
    os.makedirs(folder)
    with open(os.path.join(folder, "version.json"), "w") as f:
        f.write('{"house_looks": %d}' % hl.VERSION)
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


# ---------------------------------------------------------------- the parts modelled in Blender
BOX = (0.1, 0.2, 0.3, 0.4)


def kit():
    return house_parts.Kit([BOX] * 4, BOX, hl.ATLAS, hl.LIT)


def test_every_part_is_whole_and_of_known_classes():
    k = kit()
    assert {"head_coppi", "dormer_gable", "canopy_wood", "corbel", "awning", "quoin3", "far_head", "far_dormer"} <= set(k.parts)
    for name, (q, c, a, t, b) in k.parts.items():
        assert np.isfinite(q).all() and np.abs(q).max() < 5 and len(q) <= 90, name
        assert c.max() < len(k.cls) and a.min() > 0.2, name


def test_solid_parts_look_outwards():
    """The atlas is drawn from one side only: a closed part with its faces turned in would be a hole."""
    for name in ("head_pots", "canopy_slab", "corbel", "hood", "condenser", "stack"):
        q = kit().parts[name][0]
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        up = n[:, 2] > 0.9 * np.linalg.norm(n, axis=1)
        top = q[:, :, 2].max() - 0.02
        flat = (q[:, :, 2].min(1) > top) & (np.abs(n[:, 2]) > 0.9 * np.linalg.norm(n, axis=1))
        assert up[flat].all(), name


def test_parts_take_the_new_cells_of_the_atlas():
    q = hl.Quads((10.0, 20.0))
    kit().put(q, "canopy_wood", (10, 20, 3), (1, 0, 0), (0, 1, 0), (0, 0, 1), roof="piode")
    (P, uv, c, mark), = q.b[(1, hl.ATLAS)]
    assert mark == (10.0, 20.0) and P[..., 1].max() < 20.02 and uv.min() > 0 and uv.max() * 4096 < 3232          # under case_auto's cells
    boxes = [house_parts.cell_box(n) for n in house_parts.CELLS]
    size = [house_parts.cell_size(n) for n in house_parts.CELLS]
    assert all(x + s < 4096 and y + s < 3232 for (x, y), s in zip(boxes, size)) and min(min(b) for b in boxes) > 40
    assert not any(abs(a[0] - b[0]) < min(s, t) and abs(a[1] - b[1]) < min(s, t) for i, (a, s) in enumerate(zip(boxes, size)) for b, t in list(zip(boxes, size))[:i])
    a = q.arrays(np.zeros(3), [hl.ATLAS])
    assert len(a["tris"]) <= 2 * len(P) and len(a["uvs2"]) == len(a["positions"])
    assert q.arrays(np.zeros(3), [hl.ATLAS], levels=(0, 2)) is None


def house(kind, **k):
    """A house of 10 x 8 m, 6 m to the eaves, a gabled roof, a door and a window on the south front."""
    c = [(0, 0), (10, 0), (10, 8), (0, 8)]
    t, n = [], []
    for i in range(4):
        (a, b), (d, e) = c[i], c[(i + 1) % 4]
        t += [[(a, b, 0), (d, e, 0), (d, e, 6)], [(a, b, 0), (d, e, 6), (a, b, 6)]]
        n += [[(0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)][i]] * 2
    roof = np.array([[(-.5, -.5, 6), (10.5, -.5, 6), (10.5, 4, 8.6)], [(-.5, -.5, 6), (10.5, 4, 8.6), (-.5, 4, 8.6)],
                     [(-.5, 8.5, 6), (10.5, 4, 8.6), (10.5, 8.5, 6)], [(-.5, 8.5, 6), (-.5, 4, 8.6), (10.5, 4, 8.6)]], float)
    op = (np.array([(3.0, 0, 1.15), (6.0, 0, 1.6)]), np.array([(0, -1.0, 0)] * 2), np.array([(1.0, 2.3), (1.0, 1.4)]), np.array(["door", "window1"]))
    roofed = type("R", (), {"share": lambda s, P: 0.0})()
    q = hl.Quads((5.0, 4.0))
    H = house_parts.House(kit(), q, k.pop("key", "a"), kind, np.array(t, float), np.array(n, float), None, (220, 210, 190), (roof, "piode", (150, 148, 140)),
                          op, k.pop("bal", []), [], lambda p, r: False, lambda x, y: 0.0, roofed, (110, 80, 60))
    return H, q


def test_a_house_gets_a_chimney_on_its_roof_and_quoins_at_its_corners():
    seen = {}
    for i in range(12):
        H, q = house("rustico", key=str(i))
        for k, v in H.dress().items():
            seen[k] = seen.get(k, 0) + v
        P = np.concatenate([b[0].reshape(-1, 3) for (level, _), v in q.b.items() if level < 2 for b in v])
        assert P[:, 2].min() > -0.5 and P[:, 2].max() < 10.5 and np.abs(P[:, :2] - (5, 4)).max() < 6.5
    assert seen["stack"] == seen["head"] and 6 <= seen["stack"] <= 12 and seen["quoin"] > 12 * 4 * 15
    assert seen.get("canopy") and "dormer" not in seen


def test_brackets_stand_under_a_balcony_of_an_old_house_only():
    bal = [(np.array([6.0, -0.6, 3.0]), np.array([0, -1.0, 0]), 3.0, 1.2)]
    H, q = house("village", bal=bal)
    H.balconies()
    assert H.count == {"corbel": 4}
    P = np.concatenate([b[0].reshape(-1, 3) for v in q.b.values() for b in v])
    assert P[:, 2].max() <= 3.001 and -1.2 < P[:, 1].min() < -0.9 and P[:, 1].max() < 0.02
    H, q = house("block", bal=bal)
    H.balconies()
    assert "corbel" not in H.count


def test_windows_over_a_garage_door_go():
    op = hl.Openings.__new__(hl.Openings)
    op.P = np.array([(0, 0, 1.15), (0.2, 0, 1.6), (0.95, 0, 1.6), (6.0, 0, 1.6)])
    op.N = np.array([(0, -1.0, 0)] * 4)
    op.S = np.array([(2.7, 2.3), (1.0, 1.4), (0.5, 1.44), (1.0, 1.4)])
    op.K = np.array(["garage", "window1", "louvre", "window0"])
    assert (op._in_garages() == [-1, 0, 0, -1]).all()
    from scipy.spatial import cKDTree
    op.gone_tree = cKDTree(op.boxes[0])
    q = lambda x, z, w, h: [(x - w / 2, -.02, z - h / 2), (x + w / 2, -.02, z - h / 2), (x + w / 2, -.02, z + h / 2)]
    V = np.array(q(0, 1.15, 2.7, 2.3) + q(0.2, 1.6, 1.0, 1.4) + q(6, 1.6, 1.0, 1.4), float)
    assert (op.leaves(V, np.arange(9).reshape(3, 3)) == [False, True, False]).all()


def test_the_offset_of_a_plane_does_not_depend_on_where_the_house_stands():
    H, _ = house("village")
    for shift in ((0, 0, 0), (7000.0, 41000.0, 300.0)):
        n = H.n + np.random.default_rng(1).normal(0, 1e-5, H.n.shape)
        assert len(house_parts.planes(H.t + np.array(shift), n)) == 4


def test_small_parts_go_first():
    k = kit()
    assert set(house_parts.SMALL) < set(k.parts)
    q = hl.Quads((0.0, 0.0))
    k.put(q, "lamp", (0, 0, 3), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    k.put(q, "awning", (0, 0, 3), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    k.put(q, "far_head", (0, 0, 3), (1, 0, 0), (0, 1, 0), (0, 0, 1), far=True)
    assert {level for level, _ in q.b} == {0, 1, 2} and hl.DRAW_SMALL < hl.DRAW < hl.DRAW_FAR
    n = [len(q.arrays(np.zeros(3), [hl.ATLAS], levels=v)["tris"]) for v in ((0, 1), (1,), (2,))]
    assert n[0] > n[1] > n[2]


def test_the_parts_and_the_panes_of_a_tile_are_two_shapes():
    q = hl.Quads((10.0, 10.0))
    at = np.array([10.0, 10.0, 5.0])
    n = np.array([0.0, -1.0, 0.0])
    q.block(hl.ATLAS, at + np.array([[(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]]), np.zeros((1, 4, 2)), np.full((1, 4, 4), 255, np.uint8), 3)       # a shutter's front
    kit().put(q, "awning", at, (1, 0, 0), (0, 1, 0), (0, 0, 1))
    kit().put(q, "far_head", at, (1, 0, 0), (0, 1, 0), (0, 0, 1), far=True)
    white = [(0, 0), (1, 0), (1, 1), (0, 1)]
    face = [tuple(at + p) for p in ((2, 0, 0), (3, 0, 0), (3, 0, 1), (2, 0, 1))]
    for m in (hl.ATLAS, hl.TRIM, hl.TRIM_SIDE):                                         # a pane, a frame and the frame's outer side
        q.add(m, face, white)
    shapes, _ = hl.tile_work(((0, 0), [q.packed()], []))
    count = lambda d: [sum(len(cdae.mesh_arrays(m)["indices"]) // 3 for m in d["meshes"][k::2]) for k in (0, 1)]
    awning, head = (len(q.arrays(np.zeros(3), [hl.ATLAS], levels=(v,))["tris"]) - 2 for v in (1, 2))
    assert set(shapes) == {"", "_far"}
    assert count(cdae.decode(shapes[""])) == [awning + 4, awning + 2]                   # the side of the frame goes first
    assert count(cdae.decode(shapes["_far"])) == [4, 4 + head]                          # the plain head only once the parts are gone
    ends = [0.5 * 1000 * 2 * d["radius"] / d["smallestVisibleSize"] for d in map(cdae.decode, (shapes[""], shapes["_far"]))]
    assert ends[0] < 1.5 * hl.DRAW < ends[1]


def test_a_single_window_in_a_tile_is_seen_as_far_as_the_others():
    q = hl.Quads((10.0, 10.0))
    q.add(hl.ATLAS, [(10, 10, 5), (11, 10, 5), (11, 10, 6), (10, 10, 6)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    shapes, _ = hl.tile_work(((0, 0), [q.packed()], []))
    d = cdae.decode(shapes["_far"])
    sizes = np.frombuffer(d["details"][2], "<f4").reshape(-1, 13)[:, 3]
    ends = d["radius"] * 1000 / sizes
    assert set(shapes) == {"_far"} and abs(ends[0] / hl.DRAW - 1) < 0.05 and abs(ends[1] / hl.DRAW_FAR - 1) < 0.05


def test_the_window_atlas_casts_no_shadow():
    m = {x["name"]: x for x in hl.materials()}
    assert not any(m[n].get("castShadows", True) for n in (hl.ATLAS, hl.LIT, hl.GRIME))


def test_no_flower_box_before_a_garage_door():
    op = hl.Openings.__new__(hl.Openings)
    op.doors = np.array([(0, 0, 1.15)]), np.array([(0, -1.0, 0)]), np.array([(2.7, 2.3)])
    tri = lambda x, y, z: [(x - .4, y, z), (x + .4, y, z), (x + .4, y, z + .2)]
    V = np.array(tri(0, -.15, 1.0) + tri(0, -.15, 2.5) + tri(3, -.15, 1.0) + tri(0, -1.5, 1.0) + tri(0, .5, 1.0), float)
    assert op.before_doors(V, np.arange(15).reshape(-1, 3)).tolist() == [True, False, False, False, False]


def test_even_rows_makes_a_lone_french_window_ordinary():
    n = np.array([1.0, 0, 0])
    F = [(np.array([0, y, z]), n, (1.0, 1.4), "win", None) for y in (0.0, 3.0) for z in (5.0, 8.0)] + [(np.array([0, 6.0, 4.5]), n, (1.0, 2.25), "tall", None)]
    x = undressed.even_rows(F, [])[4]
    assert x[2] == (1.0, 1.4) and abs(x[0][2] + 0.7 - (4.5 + 1.125)) < 1e-6          # the top stays
    under = [(np.array([0.5, 6.0, 3.3]), n, 2.0, 1.0)]
    assert undressed.even_rows(F, under)[4][2] == (1.0, 2.25)                            # a door to a balcony stays a door
