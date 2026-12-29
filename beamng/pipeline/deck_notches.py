"""Notches in the carriageway between the deck of a bridge and the road that meets it, closed by hand.

A deck ends square at the last station of its line, the road before it begins at the edge of the survey's carriageway: where the
road widens into a roundabout the two edges part, and a triangle or a box of the lane is missing, open down to the ground
under the bridge (a player, 2026-12-28: the exit of the roundabout north of the FoxTown towards the bridge, 3 x 7 m and 4.6 m
deep, in the lane). drive_check.py did not see it, because its AI line runs beside the hole.

Each place is a table: the corners of the hole at the height of the surfaces round it, so the floor is flush with them; its open
side gets the parapet of the bridge up to the wall of the road, and a wall under it. A parapet the level has across the hole
goes (clear): bridges.py sets one where nothing but a drop is seen beyond a deck, and over the new floor it stands in the lane.
To find more: tests/ and docs/lezioni/ticino.md ("A pit beside the AI line").

A finishing step (FINISH "deck_notches", after rampe_lugano), zones of PLACES only; the floor is not laid twice, a parapet is
looked for again on a level that has it."""
import os
import sys
import numpy as np
import shapely
from scipy.interpolate import LinearNDInterpolator
import bng
import case_kit as ck
import da_renato as dr
import level_shapes as ls
import passaggi as pa
import stazioni_kit as sk
from breno import Frame
from config import LEVEL_NAME

GROUP = "deck_notches"
ROAD, PARAPET, WALL = "mp_road_asphalt", "mp_bridge_parapet", "mp_road_wall"      # the level's own, as the deck beside it
WHITE = (255, 255, 255)
HIGH, THICK = 1.0, 0.3   # m: the parapet of bridges.py
ACROSS, KEEP = 0.45, 1.0 # m round the hole a parapet across the lane reaches; m from its open side, where the parapets stay


class Mendrisio:
    """The roundabout north of the FoxTown, its western arm on the bridge over the stream."""
    ORIGIN = (8907.0, -12517.0)
    # counterclockwise: the road's edge from south to north, then the deck's edge back to the south
    RING = [(8904.25, -12520.35, 306.84), (8905.95, -12520.57, 306.81), (8907.66, -12520.78, 306.78), (8909.36, -12521.0, 306.74),
            (8909.5, -12520.0, 306.71), (8907.78, -12519.78, 306.71), (8907.44, -12519.74, 306.70), (8907.38, -12519.0, 306.71),
            (8907.34, -12518.42, 306.70), (8907.16, -12516.0, 306.67), (8907.05, -12514.51, 306.65), (8905.11, -12513.51, 306.84)]
    OPEN = (10, 11)      # the open side: from this corner to that one
    FOOT = 300.6         # the foot of the walls under it: under the bank of the stream


class Chiasso:
    """The A2 at Chiasso, where an exit leaves the bridge (13209, -16684): the parapet of the wider deck ran 3 m on into the exit
    lane, and past its corner 3 m of the edge stood open (in the level since v39, seen 2026-12-29)."""
    ORIGIN = (13207.0, -16682.0)
    RING = [(13206.71, -16679.59, 237.53), (13207.06, -16680.6, 237.51), (13207.85, -16683.0, 237.51), (13208.51, -16682.44, 237.6)]
    OPEN = (3, 0)
    FOOT = 234.5
    SPUR = [(13208.35, -16682.95), (13208.78, -16685.75), (13209.45, -16685.65), (13208.98, -16682.95)]      # the parapet that goes
    CAP = (13208.72, -16682.65)     # the inner corner of the deck's own parapet, open there without the spur


PLACES = {"ti_1_m2": Mendrisio, "ti_2_m3": Chiasso}


class Place:
    """The filling of one notch as a building of case_kit.run_step."""
    ZLO, ZHI = 0.0, 0.0                                  # cuts nothing

    def __init__(self, p):
        self.F = Frame(p.ORIGIN, (p.ORIGIN[0] + 1.0, p.ORIGIN[1]))      # u = x, v = y
        R = np.array(p.RING) - (*p.ORIGIN, 0.0)
        self.ring, self.poly = R, shapely.Polygon(R[:, :2])
        self.open, self.foot = [R[k] for k in p.OPEN], p.FOOT
        cap = getattr(p, "CAP", None)
        self.cap = None if cap is None else np.subtract(cap, p.ORIGIN)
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
        if self.cap is not None:                         # the end of the parapet beside it, from its inner corner to the new one
            for q, w in ((self.cap, P(a, THICK, 0)[:2]), (self.cap, a[:2])):
                e = np.subtract(w, q) / np.hypot(*np.subtract(w, q))
                out = np.array([e[1], -e[0]]) * (1 if np.dot([e[1], -e[0]], -t) > 0 else -1)
                face(PARAPET, (*q, a[2]), (*w, a[2]), (*w, a[2] + HIGH), (*q, a[2] + HIGH), (*out, 0), WHITE, 2.0)
        c = self.ring[0]                                 # the abutment under the edge of the deck, or one looks in from the stream
        if np.allclose(b, c):                            # the open side ends at the first corner: the road's own wall stands there
            return
        face(WALL, P(b, 0, self.foot), P(c, 0, self.foot), P(c, 0, c[2] - 0.05), P(b, 0, b[2] - 0.05), (*t, 0), WHITE, 2.0)


def textures():
    A = ck.dr.Atlas(64)
    return sk.files_of(A, np.random.default_rng(1228)), A


def across(p):
    """The rule of rewrite_dae for the shapes of the road: what stands on the edge of the hole goes, but at its open side."""
    R = np.array(p.RING)
    if hasattr(p, "SPUR"):                               # a parapet that runs on from the corner of the hole into the lane
        zone = shapely.Polygon(p.SPUR)
    else:
        zone = shapely.Polygon(R[:, :2]).buffer(ACROSS).difference(shapely.LineString(R[list(p.OPEN), :2]).buffer(KEEP))
    lo, hi = R[:, 2].max() + 0.03, R[:, 2].max() + HIGH + 0.2
    return lambda c: shapely.contains_xy(zone, c[..., 0], c[..., 1]) & (c[..., 2] > lo) & (c[..., 2] < hi)


def clear(root, p):
    """Takes the parapet across the hole out of the road's shapes (Collada: a build, or the stand-ins of swap_buildings)."""
    zi = bng.LevelFiles(root)
    rule, out = across(p), {}
    for f in zi.namelist():
        if not (f.startswith(f"levels/{LEVEL_NAME}/main/MissionGroup/roads/") and f.endswith("items.level.json")):
            continue
        for o in ls.read_rows(zi, f):
            sn = o.get("shapeName", "").lstrip("/")
            if "/roads/road_m3_" not in sn or not sn.endswith(".dae") or sn in out or sn not in zi.NameToInfo or \
                    np.abs(np.array(o["position"][:2]) - p.ORIGIN).max() > 800:
                continue
            text, n, _ = dr.rewrite_dae(zi.read(sn).decode("utf-8"), np.array(o["position"], float), rule)
            if n:
                out[sn] = text.encode("utf-8")
                print(f"deck_notches: {n} faces of a parapet across the lane taken out of {sn.rsplit('/', 1)[1]}", flush=True)
    ls.write_files(zi, out)
    return len(out)


def deck_notches_step(root, report=None):
    import area
    p = PLACES.get(LEVEL_NAME) if area.ZONE else None
    if p is None:
        print("deck_notches: no such place in this level, nothing done", flush=True)
        return 0
    clear(root, p)
    if os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print("deck_notches: the level has it already, nothing done", flush=True)
        return 0
    return ck.run_step(GROUP, [lambda: Place(p)], textures, root, report, near=0, mats=sk.materials)


if __name__ == "__main__":
    sys.exit(deck_notches_step(sys.argv[1]))
