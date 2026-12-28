"""Notches in the carriageway between the deck of a bridge and the road that meets it, closed by hand.

A deck ends square at the last station of its line, the road before it begins at the edge of the survey's carriageway: where the
road widens into a roundabout the two edges part, and a triangle or a box of the lane is missing, open down to the ground
under the bridge (a player, 2026-12-28: the exit of the roundabout north of the FoxTown towards the bridge, 3 x 7 m and 4.6 m
deep, in the lane). drive_check.py did not see it, because its AI line runs beside the hole.

Each place is a table: the corners of the hole at the height of the surfaces round it, so the floor is flush with them; its open
side gets the parapet of the bridge up to the wall of the road, and a wall under it. Nothing of the level is cut.
To find more: tests/ and docs/lezioni/ticino.md ("A pit beside the AI line").

A finishing step (FINISH "deck_notches", after rampe_lugano), zones of PLACES only; nothing on a level that has it."""
import os
import sys
import numpy as np
import shapely
from scipy.interpolate import LinearNDInterpolator
import case_kit as ck
import passaggi as pa
import stazioni_kit as sk
from breno import Frame
from config import LEVEL_NAME

GROUP = "deck_notches"
ROAD, PARAPET, WALL = "mp_road_asphalt", "mp_bridge_parapet", "mp_road_wall"      # the level's own, as the deck beside it
WHITE = (255, 255, 255)
HIGH, THICK = 1.0, 0.3   # m: the parapet of bridges.py


class Mendrisio:
    """The roundabout north of the FoxTown, its western arm on the bridge over the stream."""
    ORIGIN = (8907.0, -12517.0)
    # counterclockwise: the road's edge from south to north, then the deck's edge back to the south
    RING = [(8904.25, -12520.35, 306.84), (8905.95, -12520.57, 306.81), (8907.66, -12520.78, 306.78), (8909.36, -12521.0, 306.74),
            (8909.5, -12520.0, 306.71), (8907.78, -12519.78, 306.71), (8907.44, -12519.74, 306.70), (8907.38, -12519.0, 306.71),
            (8907.34, -12518.42, 306.70), (8907.16, -12516.0, 306.67), (8907.05, -12514.51, 306.65), (8905.11, -12513.51, 306.84)]
    OPEN = (10, 11)      # the open side: from this corner to that one
    FOOT = 300.6         # the foot of the walls under it: under the bank of the stream


PLACES = {"ti_1_m2": Mendrisio}


class Place:
    """The filling of one notch as a building of case_kit.run_step."""
    ZLO, ZHI = 0.0, 0.0                                  # cuts nothing

    def __init__(self, p):
        self.F = Frame(p.ORIGIN, (p.ORIGIN[0] + 1.0, p.ORIGIN[1]))      # u = x, v = y
        R = np.array(p.RING) - (*p.ORIGIN, 0.0)
        self.ring, self.poly = R, shapely.Polygon(R[:, :2])
        self.open, self.foot = [R[k] for k in p.OPEN], p.FOOT
        self._z = LinearNDInterpolator(R[:, :2], R[:, 2])

    def z(self, u, v):
        return self._z(np.asarray(u, float), np.asarray(v, float))

    def outline(self):
        return self.poly

    def build(self, A, g):
        pa.surface(self.m, ROAD, self.poly, self.z, WHITE, tile=4.0)
        pa.surface(self.d, WALL, self.poly, self.z, WHITE, up=False, tile=2.0, drop=-0.05)      # its underside
        a, b = self.open
        t = (b - a)[:2] / np.hypot(*(b - a)[:2])
        n = np.array([t[1], -t[0]])                      # out of the lane (the ring runs counterclockwise)
        P = lambda q, off, z: (*(q[:2] - off * n), z)
        face = self.m.face
        for off, way in ((0.0, n), (THICK, -n)):
            face(PARAPET, P(a, off, a[2]), P(b, off, b[2]), P(b, off, b[2] + HIGH), P(a, off, a[2] + HIGH), (*way, 0), WHITE, 2.0)
        face(PARAPET, P(a, 0, a[2] + HIGH), P(b, 0, b[2] + HIGH), P(b, THICK, b[2] + HIGH), P(a, THICK, a[2] + HIGH), (0, 0, 1), WHITE, 2.0)
        for q, way in ((a, -t), (b, t)):
            face(PARAPET, P(q, 0, q[2]), P(q, THICK, q[2]), P(q, THICK, q[2] + HIGH), P(q, 0, q[2] + HIGH), (*way, 0), WHITE, 2.0)
        face(WALL, P(a, 0, self.foot), P(b, 0, self.foot), P(b, 0, b[2]), P(a, 0, a[2]), (*n, 0), WHITE, 2.0)
        c = self.ring[0]                                 # the abutment under the edge of the deck, or one looks in from the stream
        face(WALL, P(b, 0, self.foot), P(c, 0, self.foot), P(c, 0, c[2] - 0.05), P(b, 0, b[2] - 0.05), (*t, 0), WHITE, 2.0)


def textures():
    A = ck.dr.Atlas(64)
    return sk.files_of(A, np.random.default_rng(1228)), A


def deck_notches_step(root, report=None):
    import area
    p = PLACES.get(LEVEL_NAME) if area.ZONE else None
    if p is None:
        print("deck_notches: no such place in this level, nothing done", flush=True)
        return 0
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("deck_notches: the level has it already, nothing done", flush=True)
        return 0
    return ck.run_step(GROUP, [lambda: Place(p)], textures, root, report, near=0, mats=sk.materials)


if __name__ == "__main__":
    sys.exit(deck_notches_step(sys.argv[1]))
