"""road_steps: the pieces of a road meet without a step, a road at another level stays, and the mesh it works on."""
import numpy as np

import road_steps
from road_humps import Mesh
from test_one_ground import sheet


def mesh(*sheets):
    T = np.concatenate([P[T] for P, T in sheets])
    return Mesh(T, np.ones(len(T), bool), np.ones(len(T), bool))


def steps(M, z):
    return np.abs(road_steps.samples(M, z)[5])


def test_two_pieces_that_lean_to_the_two_sides():
    M = mesh(sheet(40, 47, 20, 60, lambda x, y: 30 + (x - 43.5) * 0.05), sheet(40, 47, 60, 100, lambda x, y: 30 - (x - 43.5) * 0.05))
    z = M.V[:, 2]
    assert steps(M, z).max() > 0.3
    dz, rep = road_steps.close(M, z, log=lambda *a, **k: None)
    assert rep["places"] == rep["closed"] == 2 and steps(M, z + dz).max() < 0.01
    far = np.abs(M.V[:, 1] - 60) > road_steps.SPREAD[1] + 0.5
    assert (dz[far] == 0).all() and np.abs(dz).max() < 0.25
    g = np.linalg.norm(M.gradients(z + dz), axis=1)
    assert g.max() < 0.12 and (M.creases(z + dz) * M.wide).max() < 0.06


def test_a_row_of_teeth():
    """One mesh: beyond a slanting line the road leans to the other side, and the squares on the line have corners of both."""
    M = mesh(sheet(40, 47, 20, 100, lambda x, y: 30 + (x - 43.5) * np.where(y > 60 + (x - 43.5) * 3, -0.04, 0.04)))
    z = M.V[:, 2]
    dz, rep = road_steps.close(M, z, log=lambda *a, **k: None)
    before, after = (M.creases(h) * M.wide for h in (z, z + dz))
    assert before.max() > 0.2 and after.max() < 0.08 and np.abs(dz).max() < 0.25


def test_a_road_at_another_level_stays():
    M = mesh(sheet(40, 47, 20, 100, lambda x, y: 30 + 0 * x), sheet(47, 52, 20, 100, lambda x, y: 28.8 + 0 * x))
    dz, rep = road_steps.close(M, M.V[:, 2], log=lambda *a, **k: None)
    assert rep["places"] == 1 and rep["closed"] == 0 and (dz == 0).all()


def test_the_edges_of_a_large_mesh():
    """The keys of the edges overflowed in 32 bits from 46,341 vertices on: some edges were taken for others."""
    P, T = sheet(0, 299, 0, 299, lambda x, y: 0 * x)
    M = mesh((P, T))
    assert len(M.V) == 90000 and len(M.rim_edges) == 4 * 299 and len(M.E) == (3 * len(M.F) - 4 * 299) // 2
    assert (np.sort(M.F[M.EF[:, 0]], 1)[:, :, None] == M.E[:, None]).any(1).all()


def test_a_hole_at_the_edge_and_a_ramp_down_to_the_ground():
    """A hole with walls no road has is filled, also over a gully; the end of a road that goes down to the ground stays."""
    M = mesh(sheet(40, 47, 20, 100, lambda x, y: 30 - np.clip(3.4 - 1.3 * np.hypot(x - 40, y - 60.3), 0, 1.7)))
    ground = lambda x, y: np.where((np.abs(y - 60) < 3) & (x < 43), 28.4, 29.9)
    dz, _ = road_steps.close(M, M.V[:, 2], ground=ground, log=lambda *a, **k: None)
    assert np.abs(M.V[:, 2] + dz - 30).max() < 0.03
    M = mesh(sheet(40, 47, 20, 100, lambda x, y: 30 - np.clip(y - 98, 0, 2) * 0.45 * (1 + 0.2 * (x % 2))))
    dz, _ = road_steps.close(M, M.V[:, 2], ground=lambda x, y: np.where(y > 99, 29.0, 29.9), log=lambda *a, **k: None)
    assert np.abs(dz).max() < road_steps.FAR[0]


def test_the_rim_stays_at_a_pavement():
    lean = lambda x, y: 30 + (x - 43.5) * np.where(y > 60 + (x - 43.5) * 3, -0.05, 0.05)
    P, T = sheet(47, 49, 20, 100, lambda x, y: lean(np.minimum(x, 47), y) + 0.12)
    M = mesh(sheet(40, 47, 20, 100, lean))
    dz, _ = road_steps.close(M, M.V[:, 2], P[T], log=lambda *a, **k: None)
    assert np.abs(dz[M.V[:, 0] == 47]).max() <= road_steps.KERB
