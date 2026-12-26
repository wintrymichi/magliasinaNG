"""tunnel_passages: a building that stands across a road tunnel is opened along the way and nowhere else."""
import numpy as np
import shapely
import cdae
import level_shapes as ls
import tunnel_passages as tp

WAY = [{"nodes": [[0, 0, 100, 8], [0, 60, 99, 8]]}]


def slab(y, w=20.0, lo=90.0, hi=120.0):
    P = np.array([[-w, y, lo], [w, y, lo], [w, y, hi], [-w, y, hi]], float)
    return P, np.array([[0, 1, 2], [0, 2, 3]])


class Files:
    def __init__(self, data):
        self.data = data

    def read(self, name):
        return self.data


def opened(data):
    boxes = tp.ways(WAY)
    s = ls.Shape("a.cdae", [0, 0, 0], None, None, "", None, None)
    return ls.mended(Files(data), s, tp.opened(boxes, shapely.STRtree([b[0] for b in boxes])))


def faces(data):
    a = cdae.mesh_arrays(cdae.finest_meshes(cdae.decode(data))[0])
    return a["verts"].astype(float)[a["indices"].astype(int).reshape(-1, 3)], a


def test_the_wall_is_opened_along_the_way():
    P, T = slab(30.0)
    uv = np.c_[P[:, 0] / 10, P[:, 2] / 10]
    new = opened(cdae.encode(P, T, uvs=uv, material="wall"))
    F, a = faces(new)
    c = F.mean(1)
    assert not ((np.abs(c[:, 0]) < 5) & (c[:, 2] > 99.2) & (c[:, 2] < 105)).any()
    assert abs(tp.area(F) - (40 * 30 - 2 * 5.07 * (100 + 5.8 - 99 + 0.4 - 1 / 3 * 2))) < 8
    V = a["verts"].astype(float)                                 # the picture goes on over the cut
    old = faces(cdae.encode(P, T, uvs=uv, material="wall"))[1]
    k = np.linalg.lstsq(np.c_[old["verts"], np.ones(4)], old["tverts"], rcond=None)[0]
    assert np.allclose(np.c_[V, np.ones(len(V))] @ k, a["tverts"], atol=1e-3)


def test_a_second_run_changes_nothing():
    P, T = slab(30.0)
    assert opened(opened(cdae.encode(P, T, material="wall"))) is None


def test_beside_and_over_the_way_all_stays():
    for P, T in (slab(80.0), slab(30.0, lo=110.0), slab(30.0, hi=98.0)):
        assert opened(cdae.encode(P, T, material="wall")) is None


def test_paths_are_no_ways():
    assert not tp.ways([{"nodes": [[0, 0, 100, 1.6], [0, 60, 99, 1.6]]}])
