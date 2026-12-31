"""Tunnels and galleries (v3.2, issue #19): the swissTLM3D road and railway lines in a tunnel, built in the level.

Up to v3.1.1 network.py and railway.py left every tunnel out: a road or track ran into the hillside and stopped at the
portal. This finishing step builds them on the built level:
- the lines: swissTLM3D TLM_STRASSE / TLM_EISENBAHN with KUNSTBAUTE Tunnel or Galerie (data/tlm of the build, or the
  pack of beamng/ticino/dati/tunnels_tlm.json.gz that tunnels_ref.yml takes for all of Ticino), kept where at least
  one portal joins a road or track of the level (LIVE m): the swissTLM3D z of a road is its carriageway, of a track
  its rails; at a live portal the line is moved to the height of the mesh it joins, and the change faded along it;
- the tube: a deck (asphalt between kerbed walkways, or ballast, sleepers and rails), straight walls and a vault
  (PROFILE by kind), the inside faces turned in, an outer shell (SHELL m) near the portals and where the cover is
  thin, concrete of Italy;
- a portal at every live end: a headwall HEAD m thick round the opening, standing one terrain square (PORTAL_OUT)
  out of the swissTLM3D portal, with a cornice;
- the terrain: a heightfield cannot pass over a tube, so the samples whose square meets the tube's footprint where
  the ground stands between its floor and the top of its shell become holes (layer 255 of the .ter: neither drawn
  nor colliding); the parts of those squares beside the tube are closed by a cap at the ground's own heights with
  the terrain skin's earth in the terrain's colour, the shell closes the rest;
- the meshes in the way: triangles of the terrain skin, the walls, the fences and the road meshes (yards meshed on the
  DTM) inside the tube or in the opening's clearance in front of a portal, and of the skin over a hole,
  and the forest items standing in the footprint where the ground was lower than the shell, are taken out;
- lights: a SpotLight every LIGHT_STEP m under the vault, on day and night as in a real tunnel, and a lamp strip;
- the AI: a DecalRoad through every road tunnel, its ends on the AI roads at the portals.
A finishing step of build_level.py (FINISH, after vineyards_ground: the last step that changes the ground, so no step
after it reads a terrain layer 255 or rebuilds the skin over a hole); alone: python build_level.py --finish tunnels.
It also runs on a released level folder (not twice: the holes and cuts of a first run stay).
"""
import gzip, json, math, os, re, sys, time
import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates, maximum_filter1d
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import bng
import italy_mats
from config import DATA, LEVEL_NAME, ZONE, lv95_to_local

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(HERE, "..", "ticino", "dati", "tunnels_tlm.json.gz")
KINDS = {"Tunnel", "Galerie"}
UNDER = "Unterfuehrung"  # v3.8: a road under an embankment (network.ground_over) is a short tunnel with a flat ceiling
STEP = 2.0              # m between the stations of a tube
LIVE = 8.0              # m: a portal this close to a road or track mesh of the level (at the line's height) is live
LIVE_DZ = 3.0
PASS_MAX = 20000.0      # m: longest tunnel built in a zone it only passes through (passing)
PASS_PAD = 300.0        # m of built area round a zone's core (zones.OVERLAP): a portal there is the zone's own
FADE = 60.0             # m along which the height change of a live portal fades
SHELL = 0.5             # m of concrete round the tube
SHELL_NEAR = 30.0       # m from a portal where the outer shell is drawn (inside the hill nobody sees it)
COVER_THIN = 2.0        # m: where the ground stands less than this over the shell, the shell is drawn too
COVER_MIN = 0.5         # m of ground the mound keeps over the shell where the tube runs in the hill
MOUND_W = 8.0           # m beside the shell over which the mound falls back to the ground (1:1)
HEAD = 1.0              # m, thickness of a headwall
HEAD_W = 1.6            # m of headwall beside the shell
HEAD_UP = 1.4           # m of headwall over the shell
AHEAD = np.arange(0.0, 14.0)       # m in front of a portal where the height of the road is read (Tube.ahead)
JOIN_REACH = 6.0        # m: a portal with no road or track this near is closed
LINK_DZ = 1.5           # m between a portal and the AI road its own one is joined to
LINK = 5.0              # m of floor in front of a road portal, under the road's own mesh
APRON = 1.6            # m of floor in front of a headwall's face (one terrain square and a bit)
FOOT = 0.4              # m a headwall's side goes under the lowest ground at its edge
PORTAL_OUT = 1.5        # m: the headwall stands this far out of the swissTLM3D portal (one terrain square)
CLEAR = 0.25            # m: ground this far over the floor is in the way
SINK = 0.10             # m the ground lies under the floor where it was lower than that (clear_floor)
APPROACH = 10.0         # m out of a live portal where meshes in the opening's clearance are taken out
CAP_RES = 0.25          # m, grid of the cap over the holes
LIGHT_STEP = 20.0
WALK = 1.0              # m, walkway beside the carriageway
KERB = 0.15
# Twin tubes (one swissTLM3D line per carriageway, Ticino 2026-10-28): the Galleria della Collina d'Oro's lines run 10.5-18 m
# apart, and with 10.5 m of motorway carriageway each tube was 13.5 m wide over its shell and its headwall 16.7 m:
# the tubes ran into each other and each headwall closed half the other's opening. A motorway tube is now two lanes
# (8 m, 10 m inside the walls) and a headwall stops short of the twin's opening (twin_heads).
TWIN_LANE = 3.0         # m, the narrowest a road's tube gets to leave room to the one beside it (side_by_side)
TWIN_GAP = 0.3          # m a headwall keeps from the twin tube's inside wall
# One tunnel in pieces (Galleria Vedeggio-Cassarate, Ticino 2026-10-29): swissTLM3D splits a tunnel's line wherever
# its class or a junction changes. The 29 m piece in the middle had no live portal and was never built (a gap in the
# tube), and the two one-way lanes of the Cassarate portal (Einfahrt 15 m, Ausfahrt 11 m, 4.6 m apart) were two tubes
# standing in each other's lane. chain() joins pieces end to end into one tube, makes the two short lanes of one
# portal one wider piece, and leaves a branch (a service access) as a tube of its own whose joined end opens into the
# tube it meets (open_junctions).
# At a fork the lanes' lines can start beside the end of the tunnel's line, not on it: 1.4 m at the north end of the Gotthard road
# tunnel (2026-12-24). At 1 m each of the three was a tunnel with portals of its own, inside the mountain.
FORK_EASE = 80.0        # m along which a one-way bore comes from its carriageway to the end of the two-way tube it meets
JOIN = 1.6              # m: line ends this close (or in a row of such steps) are one node
BRANCH_MAX = 60.0       # m: lanes of a portal this short (or shorter) that end at portals PORTAL_SPAN apart are one
PORTAL_SPAN = 15.0
CHAIN_TURN = 50.0       # deg: at a node of three or more lines, the pair turning less than this is chained
# carriageway width (m) by swissTLM3D class; the rest of the classes are paths, never in a tunnel of the level. A road to
# a motorway in both directions (Zufahrt: 2.7 km of the Vedeggio-Cassarate) has two lanes, a one-way ramp one and a shoulder.
CARRIAGEWAY = {"1m Weg": 1.6, "2m Weg": 2.6, "3m Strasse": 3.6, "4m Strasse": 4.6, "6m Strasse": 7.0,
               "8m Strasse": 8.0, "10m Strasse": 10.0, "Autostrasse": 8.0, "Autobahn": 8.0, "Ausfahrt": 5.5,
               "Einfahrt": 5.5, "Autozug": 4.6, "Verbindung": 5.5, "Zufahrt": 7.5}
# v3.8: a line carries its cross-section along: x, y, z, carriageway width, gallery (0/1), underpass (0/1)
W, GAL, UND = 3, 4, 5
EASE = 40.0             # m along which a tube goes from its own line to the middle of the road at its portal
EASE_MAX = 5.0          # m, no more than this
BOX = 12.0              # exponent of the flat ceiling of an underpass (2: the round vault)
LEDGE = 0.35            # grade between two heights in front of a portal that no road has (no_ledge)
BOX_CROWN = (2.5, 4.6)  # m, its clear height, by the ground over it
BOX_OVER = 5.0          # m of ground over its floor that make it an underpass of full height
BOX_SHELL = 0.3         # m of concrete round it
BOX_SINK_MAX = 0.15     # ... where that is still not enough
BOX_STICKS = 0.3        # m a box may stand into the road over it (the ground and the road's slab are that thick)
BOX_ABOVE = 2.0         # m: a street that crosses it no higher than this over its floor goes through it, not over it
BOX_SMALL = 4.6         # m: a narrower way whose box would cut the road over it is not built (a subway, a cellar ramp)
BOX_WAY = 3.9           # m: a street's underpass from this width is worth more than its height: where the road over it leaves no room
BOX_LOW, BOX_SINK_LOW = 2.2, 0.22       # ... it goes down to this clear height (a van) and this grade
BOX_SINK = 0.10         # grade of the dip an underpass makes from its portals where the road over it leaves less than that
WAYS = ("1m Weg", "2m Weg")     # a footway's tunnel in the zones: WAY_CROWN m high and BOX_SHELL m thick, not a road's 5.7 m
WAY_CROWN = 2.8
GAL_LOW = 1.0           # m: a gallery opens to the side where the ground is lower than this over its floor
GAL_ANGLE = 48.0        # deg up its vault from the open side to the edge beam
GAL_POST = 5.0          # m between the posts of the open side
DRIVABILITY = {"1m Weg": 0.3, "2m Weg": 0.4, "3m Strasse": 0.75, "4m Strasse": 0.9}
# (half width inside, height of the straight walls, crown over the floor) by kind
PROFILE = {"Schmalspur": (2.6, 2.0, 5.8), "Normalspur": (3.0, 2.2, 6.8)}
ROAD_WALL, ROAD_CLEARANCE = 2.2, 4.8
VAULT_N = 12
L = f"/levels/{LEVEL_NAME}"
SHAPE_REACH = 700.0     # m: a shape whose position is further from every tube is not read (merged tiles: 384 m)
# A road over a tube's mouth (Lugano Nord, 2026-12-25): zones only, see Tube.room and lids
TRIM = 8.0             # m a portal that stands on another road goes back, at most (Tube.trim)
TRIM_LANE = 3.0        # m, half the carriageway of that road it leaves free, at most (junctions are measured wider)
ROOM_OVER = 2.5         # m: a mesh this far over the way out of a portal is another road, not its shoulder
ROOM_MIN = 1.0          # m of the carriageway another road must take before the tube is moved beside it
ROOM_BACK = (1.0, 2.0, 3.0, 4.0, 6.0)      # m in front of the portal where the room beside that road is measured
LID_LOW = 0.6           # m a road may lie under the top of the shell and still count as over the tube
LID_HIGH = 2.5          # m over the shell's top up to which its missing strip is paved (higher: a bridge, a hill)
LID_SLOPE = 0.45        # m the mesh of a road may lie off the height of its line (crossfall)
TRACK_DEEP, TRACK_WIDE = 0.6, 5.0        # m: rail, sleeper and ballast, the ground of a track lies under them (roads_over)
LOW_CROWN = 2.6         # m of clear height a short road tunnel keeps under a road or a track (under_roads)
LOW_RAIL = {"Schmalspur": 4.3, "Normalspur": 5.4}   # m of clear height a railway tube keeps under a road over it (Lugano station, 2026-12-30)
LOW_LENGTH = 250.0      # m, no longer than this
LOW_FLAT = 4.2          # m: under this its ceiling is flat
ROAD_OVER = 0.12        # m the mound and the shell of a tube stay under a road that crosses it (Biaschina, 2026-12-25)
LID_BESIDE = 6.0        # m beside the AI road where the paving the cut takes over the tube is laid again
LID_FRONT = 8.0         # m in front of a portal, beside its way out, where that road keeps its width too
CUT_GROUPS = ("terrain_skin", "walls", "fences", "roads")    # roads: the yards meshed on the DTM over a tube
BALLAST = "mp_ballast"  # zones: the shoulder of a railway over an underpass hung 0.5 m into its mouth (Goeschenen, 2026-12-25)


# ------------------------------------------------------------------ the data
def lines():
    """[(kind 'road' | 'rail', props, Q (n, 3) level coordinates)] of the tunnels and galleries."""
    src, sunk = {}, []
    for key, layer in (("roads", "TLM_STRASSE"), ("rail", "TLM_EISENBAHN")):
        p = os.path.join(DATA, "tlm", layer + ".json")
        if os.path.exists(p):
            feats = json.load(open(p))["features"]
            if key == "roads" and ZONE:
                import network
                network.portal_spikes(feats)
            src[key] = [f for f in feats if f["props"].get("KUNSTBAUTE") in KINDS | ({UNDER} if key == "roads" else set())]
            if key == "roads" and ZONE:                     # the plain roads that run under an embankment
                for f in feats:
                    for part in f["parts"] if (f["props"].get("KUNSTBAUTE") or "Keine") == "Keine" else ():
                        if len(part) > 1:
                            sunk += [("road", p2, q) for p2, q in network.sunk(f["props"], network._local(part)) if p2 is not f["props"]]
    if len(src) < 2 and os.path.exists(PACK):
        pack = json.load(gzip.open(PACK, "rt"))
        for key in ("roads", "rail"):
            src.setdefault(key, [f for f in pack[key]["features"]
                                 if f["props"].get("KUNSTBAUTE") in KINDS | ({UNDER} if key == "roads" else set())])
    out = []
    for key, feats in src.items():
        for f in feats:
            for part in f["parts"]:
                p = np.asarray(part, np.float64)
                xy = np.array([lv95_to_local(e, n) for e, n in p[:, :2]])
                out.append(("road" if key == "roads" else "rail", f["props"], np.column_stack([xy, p[:, 2]])))
    return on_the_lane(buried(out + sunk))


def buried(found):
    """The lines without the underpasses that network.py keeps as roads (the terrain model shows them) or that are paths."""
    import network
    out = []
    for kind, props, Q in found:
        if props.get("KUNSTBAUTE") == UNDER and (
                len(Q) < 2 or network.CLASSES.get(props.get("OBJEKTART"), (0, ""))[1] != "road"
                or network.ground_over(Q) <= network.UNDER_COVER):
            continue
        out.append((kind, props, Q))
    return out


def on_the_lane(found):
    """The one-way road lines, drawn on the left edge of their carriageway, on its middle (carriageways.fit, without a
    survey: half the width of the tube's carriageway)."""
    import carriageways
    import network
    roads = [k for k, (kind, p, Q) in enumerate(found) if kind == "road" and len(Q) > 1]
    if not any(carriageways.one_way(found[k][1]) for k in roads):
        return found
    ln = [(found[k][1], np.asarray(found[k][2], np.float64)) for k in roads]
    ends, pos = network.nodes_of(ln)
    ln, _ = carriageways.fit(ln, ends, pos, {p.get("OBJEKTART"): (CARRIAGEWAY.get(p.get("OBJEKTART"), 4.6), "road") for p, _ in ln},
                             [], [], lambda p: False)
    # where the bores of a motorway meet the two-way tube (the north fork of the Gotthard) their ends stay on its end: 5 m
    # aside each of the three was a tunnel with portals of its own again, one floor 3 m over the other
    fixed = np.array([found[k][2][e][:2] for k in roads if not carriageways.one_way(found[k][1]) for e in (0, -1)])
    out = list(found)
    for k, (p, Q) in zip(roads, ln):
        if len(fixed) and carriageways.one_way(p):
            Q = np.array(Q, np.float64)
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1))]
            for e in (0, -1):
                was = np.asarray(found[k][2][e][:2], np.float64)
                back = was - Q[e, :2]
                if np.linalg.norm(fixed - was, axis=1).min() <= JOIN and np.linalg.norm(back) > 1e-6:
                    t = np.clip(1 - np.abs(s - s[e]) / max(min(FORK_EASE, 0.8 * s[-1]), 1e-6), 0, 1)
                    Q[:, :2] += back * (t * t * (3 - 2 * t))[:, None]
        out[k] = ("road", p, Q)
    return out


def sections(kind, props, Q):
    """The line (n, 3) with its cross-section columns (W, GAL, UND)."""
    if Q.shape[1] > 3:
        return Q
    st = props.get("KUNSTBAUTE")
    w = CARRIAGEWAY.get(props.get("OBJEKTART", ""), 4.6) if kind == "road" else 0.0
    return np.column_stack([Q, np.full(len(Q), w), np.full(len(Q), float(st == "Galerie")), np.full(len(Q), float(st == UNDER))])


def chain(found):
    """[(kind, props, Q, joined [start, end], group)]: the lines of one tunnel joined end to end, Q with its
    cross-section along it (sections); joined says which ends meet another tunnel line
    (no portal there), group numbers the lines that meet (a group is built if any of its lines has a live portal)."""
    out = []
    for kind in ("road", "rail"):
        L = [[props, sections(kind, props, np.asarray(Q, np.float64))] for k, props, Q in found if k == kind and len(Q) >= 2]
        if not L:
            continue
        ends = np.array([Q[e, :2] for _, Q in L for e in (0, -1)])
        near = cKDTree(ends).sparse_distance_matrix(cKDTree(ends), JOIN, output_type="coo_matrix")
        near.data += 1                              # (ends at distance 0 are neighbours too)
        n_nodes, label = connected_components(near, directed=False)
        nodes = [ends[label == k].mean(0) for k in range(n_nodes)]      # node of each end: the ends within JOIN

        def node_of(p):
            nodes.append(np.asarray(p[:2], np.float64))
            return len(nodes) - 1
        E = label.reshape(-1, 2).tolist()
        alive = [True] * len(L)

        def at(k):
            return [(j, e) for j in range(len(L)) if alive[j] for e in (0, 1) if E[j][e] == k]

        def length(Q):
            return float(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1).sum())

        def away(j, e):                             # the line's points from the node out
            return L[j][1] if e == 0 else L[j][1][::-1]
        # two short lanes of one portal: one piece down their middle, as wide as both
        if kind == "road":
            for k in range(len(nodes)):
                ls = [(j, e) for j, e in at(k) if length(L[j][1]) <= BRANCH_MAX and len(at(E[j][1 - e])) == 1]
                done = False
                for a in range(len(ls)):
                    for b in range(a + 1, len(ls)):
                        (ja, ea), (jb, eb) = ls[a], ls[b]
                        A, B = away(ja, ea), away(jb, eb)
                        span = float(np.hypot(*(A[-1, :2] - B[-1, :2])))
                        if done or span > PORTAL_SPAN or ja == jb:
                            continue
                        t = np.linspace(0, 1, 12)

                        def res(Q):
                            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1))]
                            return np.column_stack([np.interp(t * d[-1], d, Q[:, c]) for c in range(A.shape[1])])
                        Ra, Rb = res(A), res(B)
                        M = (Ra + Rb) / 2               # as wide as both and the island between them, all along
                        M[:, W] += np.hypot(*(Ra[:, :2] - Rb[:, :2]).T)
                        props = dict(L[ja][0] if length(A) >= length(B) else L[jb][0])
                        props["RICHTUNGSG"] = "Falsch"  # in and out
                        L[ja] = [props, M]
                        E[ja] = [k, node_of(M[-1, :2])]
                        alive[jb] = False
                        done = True
        # groups and joints are those of the lines before chaining: lines meeting at a node
        deg = [len(at(k)) for k in range(len(nodes))]
        parent = list(range(len(L)))

        def find(j):
            while parent[j] != j:
                parent[j] = parent[parent[j]]
                j = parent[j]
            return j
        for k in range(len(nodes)):
            here = [j for j, _ in at(k)]
            for j in here[1:]:
                parent[find(j)] = find(here[0])
        # chaining: at a node of two lines, or the straightest pair of a node of more
        changed = True
        while changed:
            changed = False
            for k in range(len(nodes)):
                here = at(k)
                if len(here) < 2:
                    continue
                best = None
                for a in range(len(here)):
                    for b in range(a + 1, len(here)):
                        (ja, ea), (jb, eb) = here[a], here[b]
                        if ja == jb:
                            continue
                        A, B = away(ja, ea), away(jb, eb)
                        da = A[min(3, len(A) - 1), :2] - A[0, :2]
                        db = B[min(3, len(B) - 1), :2] - B[0, :2]
                        c = -float(da @ db) / max(np.linalg.norm(da) * np.linalg.norm(db), 1e-9)
                        turn = math.degrees(math.acos(np.clip(c, -1, 1)))
                        if (len(here) == 2 or turn < CHAIN_TURN) and (best is None or turn < best[0]):
                            best = (turn, ja, ea, jb, eb)
                if best is None:
                    continue
                _, ja, ea, jb, eb = best
                A, B = away(ja, ea), away(jb, eb)
                Q = np.vstack([A[::-1], B[1:]])            # from A's far end through the node to B's far end
                pa, pb = L[ja][0], L[jb][0]
                props = dict(pa if length(A) >= length(B) else pb)
                props["NAME"] = pa.get("NAME") or pb.get("NAME") or ""
                en = [E[ja][1 - ea], E[jb][1 - eb]]
                # a one-way tube keeps the direction of its traffic, that of the longer line
                if (ea == 0 if length(A) >= length(B) else eb == 1) and props.get("RICHTUNGSG") == "Wahr":
                    Q, en = Q[::-1], en[::-1]
                L[ja] = [props, Q]
                E[ja] = en
                alive[jb] = False
                changed = True
        base = len(out) and max(o[4] for o in out) + 1 or 0
        for j in range(len(L)):
            if alive[j]:
                jn = [deg[E[j][e]] > 1 for e in (0, 1)]
                out.append((kind, L[j][0], L[j][1], jn, base + find(j)))
    return out


def read_items(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def layer_names(b):
    """The names of the layers in the tail of a .ter: their number, then every name after its length."""
    out, p = [], 4
    for _ in range(int(np.frombuffer(b[:4], "<u4")[0]) if len(b) >= 4 else 0):
        if p >= len(b):
            return []
        out.append(b[p + 1:p + 1 + b[p]].decode("utf-8", "replace"))
        p += 1 + b[p]
    return out


class Terrain:
    """The level's .ter: heights (row 0 south), layers, and holes written back with save()."""

    def __init__(self, lv):
        blk = [o for o in read_items(os.path.join(lv, "main", "MissionGroup", "level_objects", "terrain", "items.level.json"))
               if o.get("class") == "TerrainBlock"][0]
        self.path = os.path.join(lv, os.path.basename(blk.get("terrainFile", "theTerrain.ter")))
        self.x0, self.y0, self.z0 = blk["position"]
        self.maxh = float(blk["maxHeight"])
        self.sq = float(blk.get("squareSize", 1))
        raw = open(self.path, "rb").read()
        self.n = n = int(np.frombuffer(raw[1:5], "<u4")[0])
        self.head = raw[:5]
        self.q = np.frombuffer(raw[5:5 + 2 * n * n], "<u2").reshape(n, n)
        self.lay = np.frombuffer(raw[5 + 2 * n * n:5 + 3 * n * n], "u1").reshape(n, n).copy()
        self.tail = raw[5 + 3 * n * n:]
        self.layers = layer_names(self.tail)
        self.h = self.z0 + self.q.astype(np.float64) / 65535.0 * self.maxh

    def sample(self, x, y):
        return map_coordinates(self.h, [(np.asarray(y, np.float64) - self.y0) / self.sq,
                                        (np.asarray(x, np.float64) - self.x0) / self.sq], order=1, mode="nearest")

    def inside(self, x, y):
        c, r = (x - self.x0) / self.sq, (y - self.y0) / self.sq
        return 0 <= c < self.n - 1 and 0 <= r < self.n - 1

    def save(self):
        tmp = self.path + ".part"
        with open(tmp, "wb") as f:
            f.write(self.head)
            f.write(self.q.astype("<u2").tobytes())
            f.write(self.lay.astype("u1").tobytes())
            f.write(self.tail)
        os.replace(tmp, self.path)


_ARR = re.compile(r'<float_array id="([^"]+)-pa"[^>]*>([^<]*)</float_array>')
_GEOM = re.compile(r'<geometry id="([^"]+)"[^>]*>.*?</geometry>', re.S)
_TRIS = re.compile(r'(<triangles material="([^"]*)" count=")(\d+)(">)(.*?)(<p>)([^<]*)(</p>)', re.S)


def dae_triangles(text):
    """{geometry id: [(material, (k, 3, 3) corners)]} of every geometry of a DAE (positions of the shape)."""
    out = {}
    for g in _GEOM.finditer(text):
        body = g.group(0)
        m = _ARR.search(body)
        if not m:
            continue
        V = np.fromstring(m.group(2), np.float64, sep=" ").reshape(-1, 3)
        parts = []
        for t in _TRIS.finditer(body):
            nin = t.group(5).count("<input")
            idx = np.fromstring(t.group(7), np.int64, sep=" ").reshape(-1, 3, nin)
            parts.append((t.group(2), V[idx[:, :, 0]]))
        out[g.group(1)] = parts
    return out


def dae_drop(text, drop):
    """The DAE with the triangles drop(material, corners (k, 3, 3)) -> bool (k,) marks taken out of every <triangles>
    of every geometry (positions of the shape); the vertex arrays stay. Returns (text, triangles dropped)."""
    out, pos, n = [], 0, 0
    for g in _GEOM.finditer(text):
        body = g.group(0)
        m = _ARR.search(body)
        if not m:
            continue
        V = np.fromstring(m.group(2), np.float64, sep=" ").reshape(-1, 3)
        pieces, bpos = [], 0
        for t in _TRIS.finditer(body):
            nin = t.group(5).count("<input")
            idx = np.fromstring(t.group(7), np.int64, sep=" ").reshape(-1, 3, nin)
            d = drop(t.group(2), V[idx[:, :, 0]])
            if not d.any():
                continue
            n += int(d.sum())
            keep = idx[~d]
            pieces.append(body[bpos:t.start()])
            pieces.append(t.group(1) + str(len(keep)) + t.group(4) + t.group(5) + t.group(6)
                          + " ".join(map(str, keep.ravel())) + t.group(8))
            bpos = t.end()
        if pieces:
            pieces.append(body[bpos:])
            out.append(text[pos:g.start()])
            out.append("".join(pieces))
            pos = g.end()
    out.append(text[pos:])
    return "".join(out), n


def group_shapes(lv, group):
    """[(items file, item, shape path on disk)] of the TSStatics under main/MissionGroup/<group>/ (recursive)."""
    out = []
    base = os.path.join(lv, "main", "MissionGroup", *group.split("/"))
    for dp, _, fs in os.walk(base):
        if "items.level.json" not in fs:
            continue
        p = os.path.join(dp, "items.level.json")
        for o in read_items(p):
            if o.get("class") == "TSStatic" and o.get("shapeName", "").startswith("/levels/"):
                out.append((p, o, os.path.join(lv, *o["shapeName"].split("/")[3:])))
    return out


def find_shapes(lv, group_names):
    """Every TSStatic whose items file lies under a folder named like one of group_names."""
    out = []
    for dp, _, fs in os.walk(os.path.join(lv, "main", "MissionGroup")):
        if "items.level.json" in fs and any(g in dp.replace(os.sep, "/").split("/") for g in group_names):
            p = os.path.join(dp, "items.level.json")
            for o in read_items(p):
                if o.get("class") == "TSStatic" and o.get("shapeName", "").startswith("/levels/"):
                    out.append((p, o, os.path.join(lv, *o["shapeName"].split("/")[3:])))
    return out


# ------------------------------------------------------------------ the meshes they join
class Tops:
    """Up faces of the road and track meshes near the portals: height at (x, y) or nan."""

    def __init__(self, lv, near, radius=40.0):
        tree = cKDTree(near)
        tris, kinds = [], []
        for group, kind, mats in (("roads", "road", None), ("railway", "rail", ("mp_rail_head",))):
            for _, o, path in group_shapes(lv, group):
                if not os.path.exists(path):
                    continue
                pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
                if tree.query(pos[:2], distance_upper_bound=600.0)[0] == np.inf:
                    continue
                for parts in dae_triangles(open(path, encoding="utf-8").read()).values():
                    for mat, T in parts:
                        if mats and mat.replace("-mat", "") not in mats:
                            continue
                        if kind == "road" and not mat.startswith(("mp_road", "mp_hard", "mp_sidewalk", "mp_gravel")):
                            continue
                        T = T + pos
                        c = T.mean(1)
                        k = tree.query(c[:, :2], distance_upper_bound=radius)[0] < np.inf
                        nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                        up = nz[:, 2] > 0.5 * np.linalg.norm(nz, axis=1)
                        T = T[k & up]
                        if len(T):
                            tris.append(T)
                            kinds += [kind] * len(T)
        self.T = np.concatenate(tris) if tris else np.zeros((0, 3, 3))
        self.kind = np.array(kinds)
        self.tree = cKDTree(self.T.mean(1)[:, :2]) if len(self.T) else None

    def height(self, x, y, kind, zhint, dz=LIVE_DZ):
        """Height of the up face of `kind` over (x, y) nearest zhint, within dz of it (nan if none)."""
        if self.tree is None:
            return np.nan
        if kind == "rail":
            # the rail heads are 7 cm wide: the median of the heads within 2.5 m, less nothing (z of the rails)
            near = [i for i in self.tree.query_ball_point([x, y], 2.5) if self.kind[i] == "rail"]
            z = np.array([self.T[i, :, 2].mean() for i in near])
            z = z[np.abs(z - zhint) < dz]
            return float(np.median(z)) if len(z) else np.nan
        best = np.nan
        for i in self.tree.query_ball_point([x, y], 12.0):
            if self.kind[i] != kind:
                continue
            a, b, c = self.T[i]
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d
            w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d
            w2 = 1 - w0 - w1
            if min(w0, w1, w2) < -1e-6:
                continue
            z = w0 * a[2] + w1 * b[2] + w2 * c[2]
            if abs(z - zhint) < dz and (np.isnan(best) or abs(z - zhint) < abs(best - zhint)):
                best = z
        return best


class Outside:
    """The roads of the network (work/network.npz) that a portal joins: the middle and the width of the one that goes on."""

    def __init__(self, segs, st):
        k = np.array([s["kind"] == "road" for s in segs], bool)[st["seg"]]
        same = st["seg"][1:] == st["seg"][:-1]
        x, y = st["x"], st["y"]
        d = np.column_stack([np.diff(x), np.diff(y)])
        d[~same] = 0
        T = np.zeros((len(x), 2))
        T[:-1] += d
        T[1:] += d
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        self.xy, self.z = np.column_stack([x, y])[k], st["z_tlm"][k]
        self.T, self.w = T[k], st["width"][k]
        self.lane = np.array([bool(s.get("separated")) for s in segs], bool)[st["seg"]][k]      # of a road with one line for each way
        self.link = np.array([s.get("class") == "Verbindung" for s in segs], bool)[st["seg"]][k]       # joins the lines of one road
        self.tree = cKDTree(self.xy) if k.any() else None

    @classmethod
    def load(cls):
        import network
        try:
            segs, st, _ = network.load()
        except (FileNotFoundError, OSError):
            print("tunnels: no work/network.npz, the portals stay on the lines of swissTLM3D", flush=True)
            return None
        return cls(segs, st)

    def __call__(self, p, t, one_way=True):
        """(move (2,), width) of the road outside the portal p (3,), t the direction out of the tunnel; None without one.
        A two-way tube (not one_way) between the two one-way lines of its road starts in the middle of them: on the nearer one a
        jamb of the Mappo-Morettina tunnel stood in the other lane (ti_m1_2, -6727, 19137, 2026-12-26)."""
        if self.tree is None:
            return None
        q = p[:2] + t * 3.0
        i = np.asarray(self.tree.query_ball_point(q, EASE_MAX + 4.0), int)
        if not len(i):
            return None
        i = i[(np.abs(self.T[i] @ t) > 0.8) & (np.abs(self.z[i] - p[2]) < LIVE_DZ)]
        d = self.xy[i] - q
        nrm = np.array([-t[1], t[0]])
        across = d @ nrm
        ok = (np.abs(d @ t) < 4.0) & (np.abs(across) <= EASE_MAX)
        if not ok.any():
            return None
        j = np.flatnonzero(ok)[np.argmin(np.abs(across[ok]))]
        if not one_way and self.lane[i[j]]:
            other = np.flatnonzero(ok & self.lane[i] & (across * across[j] < 0) & (self.T[i] @ self.T[i[j]] < 0))
            if len(other):
                o = other[np.argmin(np.abs(across[other]))]
                return nrm * (across[j] + across[o]) / 2, float(abs(across[j] - across[o]) + (self.w[i[j]] + self.w[i[o]]) / 2)
        return nrm * across[j], float(self.w[i[j]])


    def across(self, p, t, half):
        """Does a road that goes elsewhere pass where the headwall of the portal p stands (half: half its width)?"""
        if self.tree is None:
            return False
        i = np.asarray(self.tree.query_ball_point(p[:2], half + 2.0), int)
        if not len(i):
            return False
        d = self.xy[i] - p[:2]
        nrm = np.array([-t[1], t[0]])
        return bool(np.any((np.abs(self.T[i] @ t) < 0.85) & (np.abs(self.z[i] - p[2]) < 1.5) & (np.abs(d @ t) < 2.0) &
                           (np.abs(d @ nrm) < half + 0.5 * self.w[i])))


def no_ledge(zs, z):
    """Heights in front of a portal (at AHEAD): the nearest ones go (nan) where they stand on a ledge, steeper from the next than
    any road (LEDGE) and farther from the height z of the line itself. At a portal the paving of the survey runs on under the hill and was lifted to the ground over it: the
    floor of the tunnel of Mergoscia started 1.2 m over the road, with a step (ti_0_3, -3067, 23918)."""
    k = np.flatnonzero(np.isfinite(zs))
    for a, b in zip(k[:-1], k[1:]):
        if AHEAD[b] <= JOIN_REACH and abs(zs[b] - zs[a]) > max(LEDGE * (AHEAD[b] - AHEAD[a]), 0.25) and abs(zs[a] - z) > abs(zs[b] - z):
            zs[:b] = np.nan


# ------------------------------------------------------------------ one tunnel
class Tube:
    """One tunnel. Its cross-section is drawn once, for the carriageway of most of its length (cw); where the carriageway is
    wider (the two lanes of a portal, a width that changes) frame() and local() stretch it: across the carriageway in
    proportion, the walkways and walls moved out as they are. Everything else speaks of the drawn cross-section."""

    def __init__(self, kind, props, Q, joined=(False, False), group=None):
        self.kind, self.props = kind, props
        self.joined, self.group = list(joined), group
        Q = sections(kind, props, np.asarray(Q, np.float64))
        art = props.get("OBJEKTART", "")
        # stations every STEP m along the line (xy smoothed a little), its own z
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1))]
        self.length = float(d[-1])
        s = np.linspace(0, d[-1], max(2, int(math.ceil(d[-1] / STEP)) + 1))
        P = np.column_stack([np.interp(s, d, Q[:, k]) for k in range(Q.shape[1])])
        sect, P = P[:, 3:], P[:, :3]
        if len(P) > 4:
            for k in (0, 1):
                inner = gaussian_filter1d(P[:, k], 1.0, mode="nearest")
                P[1:-1, k] = inner[1:-1]
        self.gallery = sect[:, 1] > 0.5
        self.open_side = np.zeros(len(s), int)              # 1 / -1: the side of a gallery without a wall (look_out)
        self.box = kind == "road" and float(np.mean(sect[:, 2])) > 0.5
        self.power = BOX if self.box else 2.0
        self.low = False                                    # a road tunnel under a road or a track (under_roads)
        self.sticks = 0.0                                   # m a box stands into the road over it (under)
        if kind == "road":
            w = maximum_filter1d(sect[:, 0], 3, mode="nearest")
            w = np.maximum(gaussian_filter1d(w, 4.0, mode="nearest"), sect[:, 0]) if len(w) > 3 else w
            self.cw = float(np.median(w))
            self.hw = self.cw / 2 + WALK
            self.wall, self.crown = ROAD_WALL, ROAD_CLEARANCE + 0.9
            if self.box:
                self.set_crown(BOX_CROWN[1])
            self.half = w / 2                               # m, half the carriageway at every station
            # the Visierstollen at Wassen (1 m wide, ti_m3_9) passes 3.5 m under a road: its vault stood 2.6 m over it
            self.way = bool(ZONE) and not self.box and art in WAYS
            if self.way:
                self.set_crown(WAY_CROWN)
        else:
            self.hw, self.wall, self.crown = PROFILE.get(art, PROFILE["Normalspur"])
            self.cw = 0.0
            self.half = np.zeros(len(s))
        self.shell = BOX_SHELL if self.box or getattr(self, "way", False) else SHELL
        self.head_up = 0.4 if self.box else HEAD_UP
        self.head_up_at = [self.head_up, self.head_up]      # at each end (low_heads)
        self.no_cornice = [False, False]
        self.hw_out = self.hw + self.shell
        self.s, self.P = s, P
        self.turn()
        self.live = [False, False]
        self.ahead = [None, None]                           # heights of the road in front of each portal, at AHEAD m (join)
        self.room_at = [None, None]                         # (middle, width) left beside a road over the way out (room)
        self.head_w = [{1: None, -1: None}, {1: None, -1: None}]   # per end, per side: headwall width (twin_heads)
        # the floor: the carriageway (road) or the top of the ballast (rail: swissTLM3D gives the rails)
        import railway
        self.rail_drop = 0.0 if kind == "road" else railway.RAIL_H + railway.SLEEPER_H
        self.floor = P[:, 2] - self.rail_drop

    def turn(self):
        """The directions along and across the line from its points."""
        T = np.gradient(self.P[:, :2], axis=0)
        self.T = T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        self.N = np.column_stack([-self.T[:, 1], self.T[:, 0]])
        self._tree = None

    def set_crown(self, crown):
        self.crown = float(crown)
        self.wall = max(self.crown - 0.6, 1.0)

    @property
    def grow(self):
        """m the widest place of the tube is wider on each side than the drawn cross-section."""
        return float(max(0.0, self.half.max() - self.cw / 2))

    @property
    def one_way(self):
        return self.props.get("RICHTUNGSG") == "Wahr"

    def out(self, i, n):
        """m across at station(s) i of the place n of the drawn cross-section."""
        c = self.cw / 2
        if c <= 0:
            return n
        a, h = np.abs(n), self.half[i]
        return np.where(a <= c, n * h / c, np.sign(n) * (a + h - c))

    def back(self, i, n):
        """The place of the drawn cross-section of a point n m across at station(s) i."""
        c = self.cw / 2
        if c <= 0:
            return n
        a, h = np.abs(n), self.half[i]
        return np.where(a <= h, n * c / np.maximum(h, 1e-6), np.sign(n) * (a - h + c))

    def arch(self, t):
        """Height of the vault over the walls, 0-1, at t (0 the axis, 1 the wall)."""
        p = self.power
        return np.maximum(1 - np.clip(np.abs(t), 0, 1) ** p, 0) ** (1 / p)

    def ease(self, outside):
        """v3.8: at a portal the tube starts on the middle of the road outside, and goes to its own line over EASE m; an
        underpass is as wide as the roads it joins."""
        if self.kind != "road" or outside is None:
            return
        D, wide = np.zeros((len(self.s), 2)), []
        reach = min(EASE, 0.5 * self.length)
        for e, (i, sgn) in enumerate(((0, -1), (len(self.s) - 1, 1))):
            if self.joined[e]:
                continue
            hit = outside(self.P[i], self.T[i] * sgn, self.one_way or not ZONE)
            if hit is None:
                continue
            move, w = hit
            wide.append(w)
            u = np.clip(1 - (self.s if e == 0 else self.s[-1] - self.s) / reach, 0, 1)
            D += move * (u * u * (3 - 2 * u))[:, None]
        self.P[:, :2] += D
        self.turn()
        if self.box and wide:
            w = float(np.clip(np.mean(wide), self.cw, 2.2 * self.cw))
            self.cw, self.half = w, np.full(len(self.s), w / 2)
            self.hw = w / 2 + WALK
            self.hw_out = self.hw + self.shell

    def trim(self, outside):
        """Ticino zones: a portal in the middle of another road goes back into the hill until its headwall is clear of that road
        (no more than TRIM m). swissTLM3D ends the short tunnel of a house on the axis of the street: 8 m of concrete stood across
        the whole street (ti_m1_2, -5494, 20733, 2026-12-26). Before join. Returns the metres taken off at each end."""
        off = [0.0, 0.0]
        if self.kind != "road" or outside is None or outside.tree is None:
            return off
        W = self.hw_out + HEAD_W
        for e, sgn in ((0, -1), (1, 1)):
            i = 0 if e == 0 else len(self.s) - 1
            if self.joined[e]:
                continue
            p, t = self.P[i], self.T[i] * sgn
            k = np.asarray(outside.tree.query_ball_point(p[:2], W + TRIM), int)
            if not len(k):
                continue
            d = outside.xy[k] - p[:2]
            along, across, half = d @ t, d @ np.array([-t[1], t[0]]), np.minimum(outside.w[k] / 2, TRIM_LANE)
            cross = np.abs(outside.T[k] @ t)
            ok = (cross < 0.7) & ~outside.link[k] & (np.abs(across) < W) & (np.abs(outside.z[k] - p[2]) < 1.5) & (along > -TRIM)
            if not ok.any():
                continue
            lack = PORTAL_OUT + HEAD + 0.3 - float((along - half * np.sqrt(1 - cross ** 2))[ok].min())
            if lack < 0.3:
                continue
            n = int(math.ceil(lack / STEP))
            if lack > TRIM or len(self.s) - n < 6:
                print("tunnels: the portal at %s stands on another road, %.1f m too far out: left there" % (p[:2].round().tolist(), lack), flush=True)
                continue
            keep = slice(n, None) if e == 0 else slice(None, -n)
            for a in ("s", "P", "T", "N", "half", "floor", "gallery", "open_side"):
                setattr(self, a, getattr(self, a)[keep])
            self.s = self.s - self.s[0]
            self._tree = None
            off[e] = n * STEP
            print("tunnels: the portal at %s stood on another road: %.0f m back" % (p[:2].round().tolist(), n * STEP), flush=True)
        self.length = float(self.s[-1])
        return off

    def room(self, tops):
        """A road standing over one side of the way out of a portal: the tube starts in the middle of what is left beside
        it, as wide as that, and goes to its own line and width over EASE m. One survey polygon held the slip road of
        Lugano Nord and the road on the wall beside it: 9 m were measured for a lane of 5 m, and half the mouth stood
        under the other road. After join (the heights in front)."""
        if self.kind != "road":
            return
        D, want = np.zeros((len(self.s), 2)), [None, None]
        for e, (i, sgn) in enumerate(((0, -1), (len(self.s) - 1, 1))):
            if not self.live[e]:
                continue
            t, nrm, half = self.T[i] * sgn, self.N[i], float(self.half[i])
            lo, hi, over = [], [], {1: 0, -1: 0}
            for back in ROOM_BACK:
                z0 = float(np.interp(back, AHEAD, self.ahead[e])) + self.rail_drop
                n = np.arange(-half - 1.0, half + 1.01, 0.25)
                q = self.P[i, :2] + t * back + nrm * n[:, None]
                z = np.array([tops.height(x, y, self.kind, z0, dz=12.0) for x, y in q]) - z0
                flat = np.abs(z) < 0.35 + 0.05 * np.abs(n)
                if not flat.any():
                    continue
                k = np.flatnonzero(flat)
                a = b = k[np.argmin(np.abs(n[k]))]          # the flat piece nearest the line
                while a - 1 in k:
                    a -= 1
                while b + 1 in k:
                    b += 1
                lo.append(n[a])
                hi.append(n[b])
                with np.errstate(invalid="ignore"):
                    high = z > ROOM_OVER
                over[-1] += bool(high[:a].any())
                over[1] += bool(high[b + 1:].any())
            if len(lo) < 3:
                continue
            a = float(np.median(lo)) if 2 * over[-1] > len(lo) else -half
            b = float(np.median(hi)) if 2 * over[1] > len(lo) else half
            a, b = max(a, -half), min(b, half)
            if 2 * half - (b - a) < ROOM_MIN:
                continue
            b = min(b, float(np.median(hi)) + 0.5) if a > -half else b      # and no wider than the lane on the other side
            a = max(a, float(np.median(lo)) - 0.5) if b < half else a
            w = max(b - a, 3.0)
            self.room_at[e] = ((a + b) / 2, w)
            u = np.clip(1 - (self.s if e == 0 else self.s[-1] - self.s) / min(EASE, 0.5 * self.length), 0, 1)
            D += nrm * (a + b) / 2 * (u * u * (3 - 2 * u))[:, None]
            want[e] = w
        if want == [None, None]:
            return
        w0, w1 = (2 * float(self.half[i]) if w is None else w for i, w in ((0, want[0]), (-1, want[1])))
        u = np.clip(self.s / self.s[-1], 0, 1)
        self.half = (w0 + (w1 - w0) * u * u * (3 - 2 * u)) / 2
        self.cw = float(np.median(2 * self.half))
        self.hw = self.cw / 2 + WALK
        self.hw_out = self.hw + self.shell
        self.P[:, :2] += D
        self.turn()
        print("tunnels: %s at %s starts beside the road over its mouth: %s" % (
            self.props.get("OBJEKTART"), self.P[0, :2].round().tolist(),
            ["%.1f m aside, %.1f m wide" % r if r else "-" for r in self.room_at]), flush=True)

    def under(self, ter, roads=()):
        """An underpass as high as the ground over it lets it (BOX_CROWN), the top of its slab under the road above. roads (roads_over):
        where a road crosses it on a bridge the ground says nothing, it lies on the floor: the box took its full 4.6 m and stood
        1.6 m out of the lake road of Morcote, a wall from side to side (ti_1_m1, 5508, -7000, 2026-12-26)."""
        if not self.box:
            return
        g = np.max([ter.sample(self.P[:, 0] + self.N[:, 0] * o, self.P[:, 1] + self.N[:, 1] * o)
                    for o in (0.0, -self.hw / 2, self.hw / 2)], axis=0) - self.floor
        if len(roads):
            s, n, i = self.local(roads[:, :2])
            z = roads[:, 2] - self.floor[i]
            k = (np.abs(n) < roads[:, 3] / 2 + 1.0) & (s >= self.s[0]) & (s <= self.s[-1]) & (z > LOW_CROWN - LID_LOW) & (z < BOX_CROWN[1] + 1.0)
            for j in np.unique(i[k]):
                road = float(z[k & (i == j)].min())
                if g[j] < road - 0.5:
                    g[j] = road
        # the stations under the road, not the slopes at the portals (nor only those under a hill higher than the road)
        over = g > max(1.5, 0.7 * min(float(g.max()), BOX_OVER))
        if not over.any():
            return
        room = g - self.shell - 0.3
        # the first station behind a portal, on the slope of the terrain model there, where the next one has all the room there is:
        # the headwall holds that. The floor went down 0.5 m for it 6 m behind the portal, and up again (Lugano station, 2026-12-30)
        for a, b in ((1, 2), (-2, -3)) if ZONE and len(g) > 6 else ():
            if over[a] and room[a] < BOX_CROWN[1] <= room[b]:
                over[a] = False
        self.set_crown(np.clip(np.percentile(room[over], 20), *BOX_CROWN))
        ends = np.minimum(self.s, self.s[-1] - self.s)
        tries = [(self.crown, BOX_SINK), (self.crown, BOX_SINK_MAX)]     # a dip: the deepest the grade allows, no more than is missing
        if self.cw >= BOX_WAY:
            less = np.arange(self.crown - 0.1, BOX_LOW - 0.01, -0.1)     # first lower, down to BOX_CROWN, then steeper and lower still
            tries += [(c, BOX_SINK_MAX) for c in less[less >= BOX_CROWN[0] - 0.01]]
            tries += [(c, BOX_SINK_LOW) for c in np.r_[min(self.crown, BOX_CROWN[0]), less[less < BOX_CROWN[0] - 0.01]]]
        for crown, sink in tries:
            lack = np.where(over, np.maximum(crown - room, 0.0), 0.0)
            if crown == self.crown and lack.max() <= 0.05:
                return
            dip = np.minimum(sink * np.maximum(ends - 1.0, 0), lack.max())
            dip = gaussian_filter1d(dip, 1.5, mode="constant") if len(dip) > 8 else dip
            dip[[0, -1]] = 0.0
            self.sticks = float((lack - dip).max())
            if self.sticks <= BOX_STICKS:
                break
        if crown < self.crown:
            self.set_crown(crown)
        self.P[:, 2] -= dip
        self.floor = self.P[:, 2] - self.rail_drop

    def under_roads(self, over, ter):
        """The vault under what crosses it, `over` (roads_over): a railway tube as low as LOW_RAIL (it went only LID_LOW
        lower and left a road it could not pass under alone: the tube of the Ponte Tresa line stood 0.45 m out of the street at the
        station of Lugano and threw a car over the wall, ti_1_0, 6056, 1326, supervince07, 2026-12-30), a road tunnel as low as LOW_CROWN. A short road tunnel also fits under the ground there: the ways to the garages of
        Castagnola and the underpasses of the station of Chiasso, which swissTLM3D calls tunnels, stood 1-2 m out of the ground,
        and the mound over them buried streets and tracks (2026-12-25)."""
        if self.box or getattr(self, "way", False):
            return
        want, road = self.crown, self.kind == "road"
        rail = min(LOW_RAIL.get(self.props.get("OBJEKTART"), 5.4), self.crown)
        if len(over):
            s, n, i = self.local(over[:, :2])
            room = over[:, 2] - self.floor[i] - self.shell - ROAD_OVER
            mouth = PORTAL_OUT + HEAD + over[:, 3] / 2      # the headwall too stands under the road that passes over the portal
            k = (np.abs(n) < over[:, 3] / 2 + 1.0) & (s >= self.s[0] - mouth) & (s <= self.s[-1] + mouth) & (room > (LOW_CROWN if road else rail) - LID_LOW)
            if k.any():
                least = rail if not road else LOW_CROWN if self.length <= LOW_LENGTH else ROAD_CLEARANCE
                want = min(want, max(float(room[k].min()), least))
        mid = (self.s > 8.0) & (self.s < self.s[-1] - 8.0)
        if road and self.length <= LOW_LENGTH and not self.gallery.any() and mid.any():
            g = np.median([ter.sample(self.P[:, 0] + self.N[:, 0] * o, self.P[:, 1] + self.N[:, 1] * o)
                           for o in (0.0, -self.hw / 2, self.hw / 2)], axis=0) - self.floor
            room = float(np.percentile(g[mid], 20)) - self.shell - 0.3
            if room > 1.5:                                  # less: the terrain model of a cutting, not a roof
                want = min(want, max(room, 3.0 if self.cw < 5.0 else 4.0))
        if want < self.crown:
            self.low = want < LOW_FLAT
            if self.low:                                    # a flat ceiling, or the walls would lean into the lane
                self.power = BOX
                self.set_crown(want)
            else:
                self.crown = want

    def look_out(self, ter):
        """The open side of a gallery: where the ground beside it falls away on one side."""
        if self.kind != "road" or not self.gallery.any():
            return
        low = {}
        for sg in (1, -1):
            g = np.full(len(self.s), np.inf)                # the terrain model is smoothed over the gallery's roof: up to 8 m out
            for more in (3.0, 5.5, 8.0):
                n = sg * (self.hw_out + more + self.half - self.cw / 2)
                g = np.minimum(g, ter.sample(self.P[:, 0] + self.N[:, 0] * n, self.P[:, 1] + self.N[:, 1] * n))
            low[sg] = np.where(self.gallery & (g < self.floor + GAL_LOW), self.floor - g, -np.inf)
        side = np.where(low[1] >= low[-1], 1, -1) * (np.maximum(low[1], low[-1]) > -np.inf)
        for sg in (1, -1):                                  # runs of 10 m and more, 4 m from the portals
            k = np.flatnonzero((side == sg) & (self.s > 4.0) & (self.s < self.s[-1] - 4.0))
            for a, b in runs(k) if len(k) else []:
                if self.s[b] - self.s[a] >= 10.0:
                    self.open_side[a:b + 1] = sg

    def join(self, tops):
        """Live portals: the line moved to the mesh it joins there, the change faded over FADE m."""
        dz = np.zeros(len(self.s))
        for e, (i, sgn) in enumerate(((0, -1), (len(self.s) - 1, 1))):
            if self.joined[e]:                  # another tunnel line goes on there: no portal
                continue
            p, t = self.P[i], self.T[i] * sgn
            zs = np.full(len(AHEAD), np.nan)
            hint = p[2]
            # beside the axis too: the two lanes of a portal made one piece (chain) may have an island between them
            nrm = np.r_[-t[1], t[0]]
            for j, back in enumerate(AHEAD):
                for off in (0.0, self.cw / 4, -self.cw / 4):
                    q = p[:2] + t * back + nrm * off
                    z = tops.height(q[0], q[1], self.kind, hint)
                    if np.isfinite(z):
                        zs[j] = hint = z
                        break
            if ZONE:
                no_ledge(zs, p[2])
            ok = np.isfinite(zs)
            if ok[AHEAD <= JOIN_REACH].any():
                self.live[e] = True
                k = np.flatnonzero(ok)[:4]                  # the line of the road up to the portal, where its mesh ends before it
                g = np.polyfit(AHEAD[k], zs[k], 1)[0] if len(k) > 1 else 0.0
                z0 = float(zs[k[0]] - np.clip(g, -0.15, 0.15) * AHEAD[k[0]])
                self.ahead[e] = np.interp(AHEAD, np.r_[0.0, AHEAD[ok]], np.r_[z0, zs[ok]]) - self.rail_drop
                change = z0 - p[2]
                w = np.clip(1 - (self.s if e == 0 else self.s[-1] - self.s) / min(FADE, self.s[-1]), 0, 1)
                dz += change * w
        self.P[:, 2] += dz
        self.floor = self.P[:, 2] - self.rail_drop

    # ---- geometry
    def ring(self):
        """Inside outline of the cross-section: (n across, z over the floor), right floor corner to left floor corner."""
        a = np.linspace(0, math.pi, VAULT_N + 1)
        co, si, q = np.cos(a), np.sin(a), 2 / self.power
        vault = np.column_stack([self.hw * np.sign(np.round(co, 9)) * np.abs(co) ** q,
                                 self.wall + (self.crown - self.wall) * np.maximum(si, 0) ** q])
        return np.vstack([[self.hw, 0.0], vault, [-self.hw, 0.0]])

    def extrados(self, n):
        """Height of the top of the shell over the floor at n across (nan outside it)."""
        n = np.abs(np.asarray(n, np.float64))
        r = self.hw_out
        z = self.wall + (self.crown + self.shell - self.wall) * self.arch(n / r)
        return np.where(n <= r, z, np.nan)

    def frame(self, i, n, z):
        """Level coordinates of (n across, z over the floor) at station i."""
        c = self.P[i, :2] + self.N[i] * self.out(i, n)
        return np.r_[c, self.floor[i] + z]

    def sweep(self, outline, i0, i1, inward):
        """Triangles of an outline [(n, z)] swept from station i0 to i1."""
        tris = []
        for i in range(i0, i1):
            A = [self.frame(i, n, z) for n, z in outline]
            B = [self.frame(i + 1, n, z) for n, z in outline]
            for k in range(len(outline) - 1):
                q = [A[k], B[k], B[k + 1], A[k], B[k + 1], A[k + 1]]
                tris += q if not inward else [q[0], q[2], q[1], q[3], q[5], q[4]]
        return np.array(tris, np.float64).reshape(-1, 3, 3) if tris else np.zeros((0, 3, 3))

    def orient(self, T, i_mid, inside):
        """Turn triangles to face the axis (inside True) or away from it."""
        if not len(T):
            return T
        c = T.mean(1)
        # the axis point nearest each triangle: project on the station frame
        k = np.clip(np.searchsorted(self.s, self.s_of(c[:, :2])), 0, len(self.s) - 1)
        ax = np.column_stack([self.P[k, :2], self.floor[k] + self.crown * 0.45])
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        out = ((c - ax) * nrm).sum(1) > 0
        flip = out if inside else ~out
        T = T.copy()
        T[flip] = T[flip][:, ::-1]
        return T

    def s_of(self, xy):
        tree = getattr(self, "_tree", None)
        if tree is None:
            self._tree = tree = cKDTree(self.P[:, :2])
        return self.s[tree.query(xy)[1]]

    def local(self, xy):
        """(s along, n across, station index) of points (k, 2)."""
        tree = getattr(self, "_tree", None)
        if tree is None:
            self._tree = tree = cKDTree(self.P[:, :2])
        _, i = tree.query(xy)
        d = xy - self.P[i, :2]
        along = (d * self.T[i]).sum(1)
        return self.s[i] + along, self.back(i, (d * self.N[i]).sum(1)), i


# ------------------------------------------------------------------ the step
APRON_DROP = 0.8


def apron_corners(corners, ter):
    """The outer corners of an apron on the ground there, where it lies lower than the grade of the road (by APRON_DROP at most):
    on a yard that falls to one side the plate stood over the paving as a bar of concrete 0.5 m high (ti_1_1, 8228, 8667)."""
    out = []
    for c in corners:
        g = float(np.min(ter.sample(c[:1], c[1:2])))
        out.append(np.r_[c[:2], np.clip(g - 0.03, c[2] - APRON_DROP, c[2])] if np.isfinite(g) else c)
    return out


def build_tube(tb, mats, ter=None):
    """{material: triangles} of the tube, its portals and its deck."""
    out = {}

    def add(m, T):
        if len(T):
            out.setdefault(m, []).append(T)
    m = len(tb.s)
    # the portals stand PORTAL_OUT out of the swissTLM3D ends: stations added before the first and after the last
    # (a joined end, where another tunnel line goes on, is not a portal: a token station there)
    ext = [0.1 if tb.joined[e] else PORTAL_OUT + HEAD for e in (0, 1)]
    P = tb.P
    pre = P[0] - np.r_[tb.T[0] * ext[0], 0]
    post = P[-1] + np.r_[tb.T[-1] * ext[1], 0]
    for e, q in enumerate((pre, post)):                     # on the grade of the road outside
        if tb.ahead[e] is not None:
            q[2] = np.interp(ext[e], AHEAD, tb.ahead[e]) + tb.rail_drop
            tb.ahead[e] = np.interp(AHEAD + ext[e], AHEAD, tb.ahead[e])
    tb.P = np.vstack([pre, P, post])
    tb.s = np.r_[-ext[0], tb.s, tb.s[-1] + ext[1]]
    tb.T = np.vstack([tb.T[0], tb.T, tb.T[-1]])
    tb.N = np.vstack([tb.N[0], tb.N, tb.N[-1]])
    tb.floor = np.r_[pre[2] - tb.rail_drop, tb.floor, post[2] - tb.rail_drop]
    tb.half = np.r_[tb.half[0], tb.half, tb.half[-1]]
    tb.gallery = np.r_[tb.gallery[0], tb.gallery, tb.gallery[-1]]
    tb.open_side = np.r_[0, tb.open_side, 0]
    tb._tree = None
    m = len(tb.s)
    ring = tb.ring()
    # the walls and the vault, without the open side of a gallery (its rim: the edge beam and the posts, tunnel_interior)
    road = tb.kind == "road"
    for a, b, sg in stretches(tb.open_side):
        k0, k1 = shut(sg)
        if sg <= 0:
            add("mp_tunnel_panel" if road else "mp_tunnel_wall", tb.orient(tb.sweep(ring[:2], a, b, False), 0, True))
        if sg >= 0:
            add("mp_tunnel_panel" if road else "mp_tunnel_wall", tb.orient(tb.sweep(ring[-2:], a, b, False), 0, True))
        add("mp_tunnel_wall", tb.orient(tb.sweep(ring[1 + k0:len(ring) - 1 - k1], a, b, False), 0, True))
    # outer shell near the portals
    outer = np.column_stack([ring[1:-1, 0] * tb.hw_out / tb.hw,
                             tb.wall + (ring[1:-1, 1] - tb.wall) * (tb.crown + tb.shell - tb.wall) / (tb.crown - tb.wall)])
    outer[0, 1] = outer[-1, 1] = tb.wall
    outer = np.vstack([[tb.hw_out, -0.6], outer, [-tb.hw_out, -0.6]])
    thin = np.zeros(m, bool)
    if ter is not None:                    # thin cover: holes in the ground over the tube, the shell must close them
        for o in (-tb.hw_out, 0.0, tb.hw_out):
            g = ter.sample(tb.P[:, 0] + tb.N[:, 0] * o, tb.P[:, 1] + tb.N[:, 1] * o)
            thin |= g < tb.floor + np.nan_to_num(tb.extrados(abs(o) * 0.999), nan=tb.wall) + COVER_THIN
        thin = np.convolve(thin, np.ones(5), "same") > 0
    near = np.where((tb.s <= SHELL_NEAR) | (tb.s >= tb.s[-1] - SHELL_NEAR) | thin)[0]
    if len(near):
        for a, b in runs(near):
            for c0, c1, sg in stretches(tb.open_side[a:b + 1]):
                k0, k1 = shut(sg)
                k0, k1 = (k0 + 1 if k0 else 0), (k1 + 1 if k1 else 0)
                add("mp_tunnel_wall", tb.orient(tb.sweep(outer[k0:len(outer) - k1], a + c0, a + c1, False), 0, False))
    # the deck: inside the tube only (the road or track of the level runs up to the swissTLM3D portal)
    i0, i1 = 1, m - 2
    if tb.kind == "road":
        c = tb.cw / 2
        add("mp_road_asphalt", up(tb.sweep([(c, 0.0), (-c, 0.0)], i0, i1, False)))
        for sg in (1, -1):
            add("mp_tunnel_walk", up(tb.sweep([(sg * tb.hw, KERB), (sg * c, KERB)], i0, i1, False)))
            add("mp_tunnel_walk", tb.orient(tb.sweep([(sg * c, KERB), (sg * c, 0.0)], i0, i1, False), 0, True))
    else:
        add_track(tb, add, i0, i1)
    # a floor under the headwall and up to the swissTLM3D portal, 3 cm under the level's own track or road there:
    # the holes reach out to the headwall's face and one saw through them past the ballast (the lake under it)
    for a, b in ((0, i0), (i1, m - 1)):
        add("mp_ballast" if tb.kind != "road" else "mp_road_asphalt",
            up(tb.sweep([(tb.hw, -0.03), (-tb.hw, -0.03)], a, b, False)))
    # an apron APRON m out in front of each face, as wide as the headwall: the hole squares straddle the face and
    # beside the level's narrower track bed one saw the lake through them at the jamb feet (laptop run 7)
    W = tb.hw_out + HEAD_W
    for st, way in ((0, -1), (m - 1, 1)):
        far = tb.ahead[0 if st == 0 else 1]
        drop = 0.0 if far is None else float(np.clip(np.interp(APRON, AHEAD, far) - tb.floor[st], -0.3, 0.3))
        d = np.r_[tb.T[st] * way * APRON, drop]
        a0, a1 = tb.frame(st, W, -0.03), tb.frame(st, -W, -0.03)
        edge = [a0 + d, a1 + d]
        bed = "mp_ballast" if tb.kind != "road" else "mp_road_asphalt"
        if ZONE and road and ter is not None:
            edge = apron_corners(edge, ter)
            half = min(tb.cw / 2, W - 0.1)
            m0, m1 = tb.frame(st, half, -0.03), tb.frame(st, -half, -0.03)
            row, far_row = [a0, m0, m1, a1], [edge[0], m0 + d, m1 + d, edge[1]]
            for k in range(3):
                add(bed, up(np.array([[row[k], row[k + 1], far_row[k + 1]], [row[k], far_row[k + 1], far_row[k]]])))
            skirt = [(a0, edge[0]), (edge[0], m0 + d), (m0 + d, m1 + d), (m1 + d, edge[1]), (edge[1], a1)]
        else:
            add(bed, up(np.array([[a0, a1, a1 + d], [a0, a1 + d, a0 + d]])))
            skirt = [(a0, edge[0]), (edge[0], edge[1]), (edge[1], a1)]
        if ter is None:
            continue
        # its open edges go down FOOT under the lowest ground beside them, as the headwall's sides do: on the lake
        # side of the S portal the apron stood as a plate 1-1.5 m over the slope (laptop run 8)
        for p, q in skirt:
            t = np.linspace(0, 1, 6)[:, None]
            L = p[:2] + (q[:2] - p[:2]) * t
            g = float(np.min(ter.sample(L[:, 0], L[:, 1])))
            if g < min(p[2], q[2]) - 0.1:
                z = g - FOOT
                p2, q2 = np.r_[p[:2], z], np.r_[q[:2], z]
                quad = np.array([[p, q, q2], [p, q2, p2]])
                add("mp_tunnel_portal", np.concatenate([quad, quad[:, ::-1]]))
        if road and far is not None:                         # on along the road: its triangles that reach into the tube are cut
            c = tb.frame(st, 0.0, 0.0)
            L = [np.r_[c[:2] + tb.T[st] * way * a, h - 0.03] for a, h in zip(AHEAD, far) if a <= LINK]
            side = np.r_[tb.N[st] * tb.half[st], 0.0]
            for p, q in zip(L[:-1], L[1:]):
                add("mp_road_asphalt", up(np.array([[p + side, p - side, q - side], [p + side, q - side, q + side]])))
    if road:                               # paint, lamps, signs, niches, fans
        import tunnel_interior
        tunnel_interior.furnish(tb, add, i0, i1)
    else:                                  # lamp strips along both sides of the vault
        a = math.radians(55)
        for sg in (1, -1):
            n0 = sg * tb.hw * math.cos(a)
            z0 = tb.wall + (tb.crown - tb.wall) * math.sin(a) - 0.06
            add("mp_tunnel_lamp", tb.orient(tb.sweep([(n0 + 0.12, z0), (n0 - 0.12, z0)], i0, i1, False), 0, True))
    # headwalls at the live portals
    for e, live in enumerate(tb.live):
        if live:
            add("mp_tunnel_portal", headwall(tb, 0 if e == 0 else m - 1, 1 if e == 0 else -1, ter, tb.head_w[e]))
    return {k: np.concatenate(v) for k, v in out.items()}


def stretches(side):
    """[(first, last, value)]: the station intervals of equal open side (an interval takes its first station's)."""
    v = np.asarray(side)[:-1]
    cut = np.r_[0, np.flatnonzero(np.diff(v)) + 1, len(v)]
    return [(int(a), int(b), int(v[a])) for a, b in zip(cut[:-1], cut[1:]) if b > a]


def shut(sg):
    """Vault pieces left out from the right and from the left where side sg of a gallery is open."""
    k = int(round(GAL_ANGLE / (180.0 / VAULT_N)))
    return (k if sg > 0 else 0), (k if sg < 0 else 0)


def inside_inner(tb, P, margin=0.05, low=None):
    """Points (k, 3) inside the tube's clear space (walls and vault, over the floor), between its end stations."""
    s, n, i = tb.local(P[:, :2])
    z = P[:, 2] - tb.floor[i]
    vault = tb.wall + (tb.crown - tb.wall) * tb.arch(n / tb.hw)
    return (s >= tb.s[0]) & (s <= tb.s[-1]) & (np.abs(n) < tb.hw - margin) & (z > (margin if low is None else low)) & (z < vault - margin)


def on_lanes(tb, P):
    """Points (k, 3) at the height of the carriageway of the tube and over it."""
    s, n, i = tb.local(P[:, :2])
    return (s >= tb.s[0]) & (s <= tb.s[-1]) & (np.abs(n) < tb.cw / 2) & (np.abs(P[:, 2] - tb.floor[i]) < 0.5)


def carve(X, tubes, size=0.25, margin=0.05, low=0.0, test=None):
    """The faces X (k, 3, 3 or more: x, y, z, colours) without what stands in the clear space of the tubes, and how many it took
    something from (test(tube, points): what goes, instead of the clear space). A face that only reaches into it is cut in pieces of `size` m: dropped whole by its middle, the 2-10 m faces
    of a vault left the sky open beside the service access of the Vedeggio-Cassarate (2026-12-25)."""
    if not len(X) or not tubes:
        return X, 0
    axes = [(ot, cKDTree(np.column_stack([ot.P[:, :2], ot.floor + ot.crown / 2])), np.hypot(ot.hw + ot.grow, ot.crown / 2) + STEP) for ot in tubes]
    hit, out, todo, who = np.zeros(len(X), bool), [], X, np.arange(len(X))
    while len(todo):
        lo, hi = todo[:, :, :3].min(1), todo[:, :, :3].max(1)
        r = np.linalg.norm(hi - lo, axis=1) / 2
        near = np.any([tree.query((lo + hi) / 2)[0] < r + far for _, tree, far in axes], axis=0)
        out.append((todo[~near], who[~near]))
        T, who = todo[near], who[near]
        e = np.linalg.norm(T[:, :, :3] - T[:, [1, 2, 0], :3], axis=2)
        small = e.max(1) <= size
        inside = np.zeros(small.sum(), bool)
        for ot in tubes if small.any() else ():
            c = T[small][:, :, :3].mean(1)
            inside |= inside_inner(ot, c, margin, low) if test is None else test(ot, c)
        hit[who[small][inside]] = True
        out.append((T[small][~inside], who[small][~inside]))
        T, who, e = T[~small], who[~small], e[~small].argmax(1)     # in two across the longest edge
        k = np.arange(len(T))
        a, b, c = T[k, e], T[k, (e + 1) % 3], T[k, (e + 2) % 3]
        m = (a + b) / 2
        todo, who = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)]), np.r_[who, who]
    return np.concatenate([X[~hit]] + [T[hit[w]] for T, w in out]), int(hit.sum())


def open_junction(tb, parts, tubes):
    """Where a branch meets the tube it opens into (joined ends), the faces of either standing in the other's clear
    space go: the branch's walls across the tube's carriageway, the tube's wall across the branch's opening. A branch
    (the shorter) also loses its deck over the other's carriageway. Changes parts in place; returns the count."""
    mates = [ot for ot in tubes if ot is not tb and ot.group == tb.group]
    gone = 0
    for m in list(parts):
        T = parts[m]
        deck = tb.kind != "road" or m in ("mp_road_asphalt", "mp_tunnel_walk")
        if ZONE and not deck:
            longer = [ot for ot in mates if ot.length > tb.length]          # of a branch nothing stays on the wall of the tube
            shorter = [ot for ot in mates if ot.length <= tb.length]
            if m == "mp_tunnel_paint":                  # the lines of the tube go on over the mouth, those of the branch end there
                parts[m], n = carve(T, longer, test=on_lanes)
            else:                                       # (low: the feet of the walls go down under the floor, their tips stood on the road)
                T, n = carve(T, longer, margin=0.0, low=-0.4)
                parts[m], k = carve(T, shorter, margin=0.2, low=-0.4)
                n += k
            gone += n
            if not len(parts[m]):
                del parts[m]
            continue
        if ZONE and m == "mp_tunnel_walk":              # the walkways to the edge of the other's carriageway: a point between the two
            parts[m], n = carve(T, mates, test=on_lanes)
            gone += n
            if not len(parts[m]):
                del parts[m]
            continue
        c = T.mean(1)
        drop = np.zeros(len(T), bool)
        for ot in mates:
            box = (c[:, 0] > ot.P[:, 0].min() - ot.hw_out) & (c[:, 0] < ot.P[:, 0].max() + ot.hw_out) & \
                  (c[:, 1] > ot.P[:, 1].min() - ot.hw_out) & (c[:, 1] < ot.P[:, 1].max() + ot.hw_out)
            if not box.any():
                continue
            k = np.where(box)[0]
            hit = inside_inner(ot, c[k])
            if ZONE and m == "mp_road_asphalt" and tb.length >= ot.length:
                # the carriageway of the tube goes on over the mouth of a lower branch: 3 m of it were missing in the Steglauitunnel
                hit &= np.abs(c[k, 2] - ot.floor[ot.local(c[k, :2])[2]]) > 1.5
            if tb.length < ot.length and m in ("mp_road_asphalt", "mp_ballast", "mp_tunnel_walk"):
                s, n, i = ot.local(c[k, :2])
                z = c[k, 2] - ot.floor[i]
                on = (s >= ot.s[0]) & (s <= ot.s[-1]) & (np.abs(n) < max(ot.cw / 2, ot.hw - 1.0)) & (np.abs(z) < 0.5)
                if m != "mp_tunnel_walk":       # the floor only where the other's lies under all of the face: dropped by its
                    for v in range(3):          # middle, wedges 1 m long and 4 m wide were left open at the Gotthard's north fork
                        s, n, _ = ot.local(T[k, v, :2])
                        on &= (s >= ot.s[0]) & (s <= ot.s[-1]) & (np.abs(n) <= ot.cw / 2 + 0.05)
                    hit &= np.abs(z) > 0.5      # ... nor for standing in the other's clear space
                hit |= on
            drop[k[hit]] = True
        if drop.any():
            gone += int(drop.sum())
            parts[m] = T[~drop]
            if not len(parts[m]):
                del parts[m]
    if ZONE and tb.kind == "road":
        for ot in mates:
            if ot.kind == "road" and ot.length > tb.length:
                for m, T in crotch(tb, ot).items():
                    parts[m] = np.concatenate([parts[m], T]) if m in parts else T
    return gone


def crotch(tb, ot, res=0.25):
    """{material: triangles} behind the edge where the vaults of two road tubes meet, and under the floor between their carriageways.
    The two tubes are cut out of each other in small pieces: between these one saw the sky, the hill and the grass of the gore
    (Gotthard, north fork, -22570, 74880; Vedeggio-Cassarate at Cassarate; in the game, 2026-12-26)."""
    near = cKDTree(ot.P[:, :2]).query(tb.P[:, :2])[0] < tb.hw + ot.hw + 3.0
    out = {}
    if near.sum() < 2:
        return out
    P = tb.P[near, :2]
    reach = tb.hw + tb.grow + 1.0
    (x0, y0), (x1, y1) = np.floor(P.min(0) - reach), np.ceil(P.max(0) + reach)
    X, Y = np.meshgrid(np.arange(x0, x1 + res / 2, res), np.arange(y0, y1 + res / 2, res))
    q = np.column_stack([X.ravel(), Y.ravel()])
    both, tops, floors, off = np.ones(len(q), bool), [], [], []
    for t in (tb, ot):
        s, n, i = t.local(q)
        n = np.abs(n)
        both &= (s >= t.s[0]) & (s <= t.s[-1]) & (n < t.hw + 0.8)
        # the vault, a little wider and higher; beside it down to the floor
        v = t.wall + (t.crown + 0.15 - t.wall) * t.arch(n / (t.hw + 0.2))
        v = np.where(n < t.hw + 0.2, v, np.maximum(t.wall * (1 - (n - t.hw - 0.2) / 0.3), -0.2))
        tops.append(t.floor[i] + v)
        floors.append(t.floor[i])
        off.append(n - t.hw)
    level = np.abs(floors[0] - floors[1]) < 0.5             # not where one passes over the other
    roof = np.maximum(*tops)
    edge = both & level & (np.abs(tops[0] - tops[1]) < 1.5)
    # the floor: under all that is inside either tube
    bed = both & level & (np.minimum(*off) < 0.1)
    ground = np.where(off[0] < off[1], floors[0], floors[1]) - 0.02
    h, w = X.shape
    idx = np.arange(h * w).reshape(h, w)
    a, b, c, d = (idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel())
    for m, k, z, sides in (("mp_tunnel_wall", edge, roof, 2), ("mp_road_asphalt", bed, ground, 1)):
        V = np.column_stack([q, z])
        sq = k[a] & k[b] & k[c] & k[d]
        T = np.concatenate([V[np.column_stack([a, b, c])[sq]], V[np.column_stack([a, c, d])[sq]]])
        if len(T):
            out[m] = np.concatenate([T, T[:, ::-1]]) if sides == 2 else up(T)
    # where the branch begins it is wider than the tube on one side: that side is closed across
    for e, i in ((0, 0), (1, -1)):
        s, n, _ = ot.local(tb.P[i:i + 1 or None, :2])
        if not tb.joined[e] or not ot.s[0] + 1 < s[0] < ot.s[-1] - 1 or abs(n[0]) > ot.hw:
            continue
        g = np.arange(-tb.hw, tb.hw + res / 2, res)
        for za, zb, m in ((0.0, tb.wall, "mp_tunnel_panel"), (tb.wall, tb.crown, "mp_tunnel_wall")):
            N, Z = np.meshgrid(g, np.linspace(za, zb, int(np.ceil((zb - za) / res)) + 1))
            V = np.column_stack([tb.P[i, :2] + np.outer(N.ravel(), tb.N[i]), tb.floor[i] + Z.ravel()])
            h, w = N.shape
            idx = np.arange(h * w).reshape(h, w)
            a, b, c, d = (idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel())
            k = ~inside_inner(ot, (V[a] + V[c]) / 2, 0.15, -0.4)
            T = np.concatenate([V[np.column_stack([a, b, c])[k]], V[np.column_stack([a, c, d])[k]]])
            if len(T):
                T = np.concatenate([T, T[:, ::-1]])
                out[m] = np.concatenate([out[m], T]) if m in out else T
    return out


def runs(idx):
    """Consecutive runs of sorted station indices as (first, last) pairs (at least 2 stations)."""
    out, a = [], idx[0]
    for p, q in zip(idx[:-1], idx[1:]):
        if q != p + 1:
            if p > a:
                out.append((a, p))
            a = q
    if idx[-1] > a:
        out.append((a, idx[-1]))
    return out


def up(T):
    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2]
    T = T.copy()
    T[nz < 0] = T[nz < 0][:, ::-1]
    return T


def add_track(tb, add, i0, i1):
    import railway as rw
    gauge = rw.GAUGE.get(tb.props.get("OBJEKTART"), 1.435)
    sl_len = rw.SLEEPER_LEN.get(tb.props.get("OBJEKTART"), 2.6)
    add("mp_ballast", up(tb.sweep([(tb.hw, 0.0), (-tb.hw, 0.0)], i0, i1, False)))
    s0, s1 = tb.s[i0], tb.s[i1]
    sl = []
    for si in np.arange(s0 + rw.SLEEPER_STEP / 2, s1, rw.SLEEPER_STEP):
        i = int(min(np.searchsorted(tb.s, si), len(tb.s) - 1))
        c = tb.P[i, :2] + tb.T[i] * (si - tb.s[i])
        z = tb.floor[i]
        sl.append(rw._box(c - tb.T[i] * rw.SLEEPER_W / 2, c + tb.T[i] * rw.SLEEPER_W / 2, sl_len / 2,
                          np.array([z - 0.05] * 2), np.array([z + rw.SLEEPER_H] * 2), tb.N[i]))
    if sl:
        add("mp_sleeper", np.concatenate(sl))
    for sg in (1, -1):
        off = sg * (gauge / 2 + rw.RAIL_W / 2)
        tops, flanks = [], []
        for i in range(i0, i1):
            a, b = tb.P[i, :2] + tb.N[i] * off, tb.P[i + 1, :2] + tb.N[i + 1] * off
            zb = np.array([tb.floor[i], tb.floor[i + 1]]) + rw.SLEEPER_H
            B = rw._box(a, b, rw.RAIL_W / 2, zb, zb + rw.RAIL_H, tb.N[i])
            nz = np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0])[:, 2]
            top = nz > 0.5 * np.abs(nz).max()
            tops.append(B[top])
            flanks.append(B[~top])
        add("mp_rail_head", np.concatenate(tops))
        add("mp_rail_steel", np.concatenate(flanks))


def twin_heads(tubes, reach=40.0):
    """Per live end of every tube and per side, how far its headwall may reach: short of the inside wall of another
    tube beside it (a twin of the other carriageway) near that end. None: the full HEAD_W."""
    for tb in tubes:
        for e in (0, 1):
            if not tb.live[e]:
                continue
            i = 0 if e == 0 else len(tb.s) - 1
            p, nrm = tb.P[i, :2], tb.N[i]
            for ot in tubes:
                if ot is tb:
                    continue
                d = np.linalg.norm(ot.P[:, :2] - p, axis=1)
                near = d < reach
                if not near.any():
                    continue
                n = (ot.P[near, :2] - p) @ nrm                  # across this tube's axis
                for sg in (1, -1):
                    side = n[np.sign(n) == sg]
                    if not len(side):
                        continue
                    lim = float(np.min(np.abs(side))) - ot.hw - TWIN_GAP - ot.grow - (tb.half[i] - tb.cw / 2)
                    cur = tb.head_w[e][sg]
                    tb.head_w[e][sg] = lim if cur is None else min(cur, lim)


def heads_beside_roads(tubes, over):
    """Ticino zones: the side of a headwall ends at the edge of a road that passes beside the portal, at its height (over: roads_over).
    The old road of Mergoscia leaves the new one right at the mouth of the tunnel: the wing of the headwall stood across it
    (ti_0_3, -3063, 23920, 2026-12-26). Of a railway too: the gallery beside the Furka road (ti_m2_9, -16338, 73830).
    A road higher up, but lower than the top of the headwall, too: then the wing ends no nearer than the shell (the hairpin of the
    Furka pass over the mouth of the railway, ti_m5_8 -40448, 62297: the headwall stood as far as the middle of the road)."""
    for tb in tubes:
        top = tb.crown + tb.shell + tb.head_up
        for e, i, sgn in ((0, 0, -1), (1, -1, 1)):
            if not tb.live[e] or not len(over):
                continue
            d = over[:, :2] - tb.P[i, :2]
            along, across, z = d @ tb.T[i] * sgn, d @ tb.N[i], over[:, 2] - tb.floor[i]
            for sg in (1, -1):
                k = (along > -1.5) & (along < PORTAL_OUT + 1.0) & (across * sg > tb.hw + 0.2) & (z > -1.5) & (z < top)
                if k.any():
                    edge = across[k] * sg - over[k, 3] / 2
                    lim, cur = float(np.where(z[k] < 1.5, edge, np.maximum(edge, tb.hw_out)).min()), tb.head_w[e][sg]
                    tb.head_w[e][sg] = lim if cur is None else min(cur, lim)


def branches(tubes):
    """Ticino zones: a road tube that ends inside a longer one is a branch of it (chain finds only those whose lines share a node):
    it opens into it, without a portal of its own there. Beside the Brueggwaldbodengalerie the headwall of a side road stood in the
    gallery and its carriageway was missing (ti_m3_9, -22759, 72660, 2026-12-26). Before join. Returns how many ends."""
    n = 0
    for tb in tubes:
        for e, i in ((0, 0), (1, -1)):
            if tb.kind != "road" or tb.joined[e]:
                continue
            p = tb.P[i:i + 1 or None] + [0, 0, 1.0]
            for ot in tubes:
                if ot is not tb and ot.kind == "road" and ot.length > tb.length and ot.group != tb.group and \
                        np.all(ot.P[:, :2].min(0) - 10 < p[0, :2]) and np.all(ot.P[:, :2].max(0) + 10 > p[0, :2]) and \
                        inside_inner(ot, p, -0.5)[0] and abs(float(ot.floor[ot.local(p[:, :2])[2][0]]) - float(tb.floor[i])) < 1.5:
                    old = tb.group
                    for other in tubes:
                        if other.group == old:
                            other.group = ot.group
                    tb.joined[e] = True
                    n += 1
                    print("tunnels: %s at %s opens into the tube beside it" % (tb.props.get("OBJEKTART"), p[0, :2].round().tolist()), flush=True)
                    break
    return n


def low_heads(tubes, over):
    """Ticino zones: a headwall no higher than the road that passes over its portal (over: roads_over). Its top stood 1.7 m out of the
    carriageway of a bridge at Chiasso (ti_2_m3, 12870, -16766, 2026-12-26)."""
    for tb in tubes:
        for e, i, sgn in ((0, 0, -1), (1, -1, 1)):
            if tb.joined[e] or not len(over):
                continue
            d = over[:, :2] - tb.P[i, :2]
            along, across, half = d @ tb.T[i] * sgn, d @ tb.N[i], over[:, 3] / 2
            z = over[:, 2] - tb.floor[i]
            k = (along > -half) & (along < PORTAL_OUT + HEAD + half) & (np.abs(across) < tb.hw_out + HEAD_W + half) & \
                (z > tb.crown) & (z < tb.crown + tb.shell + tb.head_up + 0.3)
            if k.any():
                room = float(z[k].min()) - tb.crown - tb.shell
                tb.head_up_at[e] = max(0.0, room - ROAD_OVER - 0.3)             # 0.3: the cornice
                if room < 0.35:                         # not even that: no cornice, the wall ends 5 cm under the road (Val Colla,
                    tb.head_up_at[e] = float(np.clip(room - 0.05, 0.05 - tb.shell, 0.3))         # ti_1_1, 8220, 8653: a bar in the lane)
                    tb.no_cornice[e] = True


def headwall(tb, i, inward, ter=None, widths=None):
    """A headwall HEAD m thick from station i inwards (inward +1 / -1 along the stations), round the opening. Each
    side goes down to FOOT under the lowest ground at its outer edge: on the lake side of the Vallone d'Agno the
    ground falls away beside the track and the wall stood on nothing, a gap under it (laptop run 4)."""
    ring = tb.ring()
    Wf = tb.hw_out + HEAD_W
    # each side as wide as the twin beside it leaves (never narrower than the shell round the opening)
    Ws = {sg: Wf if not widths or widths.get(sg) is None else float(np.clip(widths[sg], tb.hw + 0.2, Wf))
          for sg in (1, -1)}
    top = tb.crown + tb.shell + tb.head_up_at[0 if inward > 0 else 1]
    j = i + inward
    bot = {1: -0.6, -1: -0.6}
    if ter is not None:
        for sg in (1, -1):
            g = [float(ter.sample([tb.frame(st, sg * Ws[sg] * f, 0.0)[0]], [tb.frame(st, sg * Ws[sg] * f, 0.0)[1]])[0])
                 for st in (i, j) for f in (0.6, 1.0)]
            bot[sg] = min(-0.6, min(g) - tb.floor[i] - FOOT)
    # the face: the outer rectangle minus the opening, as a fan of quads between the opening and the rectangle
    frame = []
    k = len(ring)
    # rectangle points matched to every ring point: same n clipped to the rectangle, on its top or sides
    rect = []
    for n, z in ring:
        sg = 1 if n > 0 else -1
        if z <= tb.wall + 1e-6:
            rect.append((sg * Ws[sg], bot[sg] if z == 0.0 else z))
        else:
            rect.append((n * Ws[sg] / tb.hw, top))
    rect[0] = (Ws[1], bot[1])
    rect[-1] = (-Ws[-1], bot[-1])
    tris = []
    for st, face_out in ((i, True), (j, False)):
        for a in range(k - 1):
            p0, p1 = tb.frame(st, *ring[a]), tb.frame(st, *ring[a + 1])
            q0, q1 = tb.frame(st, *rect[a]), tb.frame(st, *rect[a + 1])
            tris += [p0, q0, q1, p0, q1, p1]
        # under the floor's edge down to the side's foot (the fan joins the floor corner to the foot diagonally)
        for sg in (1, -1):
            if bot[sg] < -0.6 + 1e-6:
                tris += [tb.frame(st, sg * tb.hw, 0.0), tb.frame(st, sg * tb.hw, bot[sg]), tb.frame(st, sg * Ws[sg], bot[sg])]
        # the corners of the rectangle above the vault's sides
        for sg in (1, -1):
            a0 = tb.frame(st, sg * Ws[sg], tb.wall)
            a1 = tb.frame(st, sg * Ws[sg], top)
            a2 = tb.frame(st, sg * tb.hw * 0.92 * Ws[sg] / Wf, top)
            tris += [a0, a1, a2]
    # the outer sides and the top of the block
    Wp, Wn = Ws[1], Ws[-1]
    for (n0, z0), (n1, z1) in (((Wp, bot[1]), (Wp, top)), ((Wp, top), (-Wn, top)), ((-Wn, top), (-Wn, bot[-1]))):
        A0, A1 = tb.frame(i, n0, z0), tb.frame(i, n1, z1)
        B0, B1 = tb.frame(j, n0, z0), tb.frame(j, n1, z1)
        tris += [A0, B0, B1, A0, B1, A1]
    # the cornice: a lip 0.25 m out over the face
    for st, sgn in ((i, -inward),) if not tb.no_cornice[0 if inward > 0 else 1] else ():
        c0 = tb.frame(st, Wp + 0.2, top) + np.r_[tb.T[st] * sgn * 0.25, 0]
        c1 = tb.frame(st, -Wn - 0.2, top) + np.r_[tb.T[st] * sgn * 0.25, 0]
        d0 = tb.frame(j, Wp + 0.2, top)
        d1 = tb.frame(j, -Wn - 0.2, top)
        lift = np.r_[0, 0, 0.3]
        tris += [c0 + lift, d0 + lift, d1 + lift, c0 + lift, d1 + lift, c1 + lift]
        tris += [c0, c0 + lift, c1 + lift, c0, c1 + lift, c1]
        tris += [c0, c1, d1, c0, d1, d0]
    T = np.array(tris, np.float64).reshape(-1, 3, 3)
    # out of the block: away from its centre
    c = (tb.frame(i, 0, top / 2) + tb.frame(j, 0, top / 2)) / 2
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    # faces of the opening's rim look into the opening: the face polygons are turned by their station
    cen = T.mean(1)
    toward = ((cen - c) * nrm).sum(1) < 0
    T[toward] = T[toward][:, ::-1]
    return T


def roads_over(lv):
    """(k, 4) x, y, z, width every metre along the AI roads of the level and the tracks of swissTLM3D in the open."""
    rows = [o["nodes"] for o in read_items(os.path.join(lv, "main", "MissionGroup", "AIRoads", "items.level.json"))
            if o.get("class") == "DecalRoad"]
    p = os.path.join(DATA, "tlm", "TLM_EISENBAHN.json")
    for f in json.load(open(p))["features"] if os.path.exists(p) else ():
        if f["props"].get("KUNSTBAUTE") not in KINDS:
            rows += [[(*lv95_to_local(e, n), z - TRACK_DEEP, TRACK_WIDE) for e, n, z in np.asarray(q, np.float64)[:, :3]] for q in f["parts"]]
    out = [np.zeros((0, 4))]
    for N in rows:
        N = np.asarray(N, np.float64)
        if len(N) > 1:
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1))]
            q = np.arange(0.0, s[-1] + 0.5, 1.0)
            out.append(np.stack([np.interp(q, s, N[:, k]) for k in range(4)], 1))
    return np.concatenate(out)


def street_through(tb, roads):
    """The height over the floor of tb at which a street (roads_over) crosses it lower than BOX_ABOVE, None: none does. The survey
    calls the ramps of the underpass of Contone a street at the height of the Cantonale (ti_1_2, 4088, 17714): the box stood on
    the ground, 2 m high, across the Cantonale."""
    if len(roads) < 2:
        return None
    s, n, i = tb.local(roads[:, :2])
    z = roads[:, 2] - tb.floor[i]
    a, b = slice(0, -1), slice(1, None)
    k = (n[a] * n[b] < 0) & (np.abs(n[b] - n[a]) > 0.5) & (np.linalg.norm(roads[a, :2] - roads[b, :2], axis=1) < 1.5) & \
        (s[a] > 1.5) & (s[a] < tb.s[-1] - 1.5) & (np.abs(z[a]) < BOX_ABOVE)
    return float(z[a][k].min()) if k.any() else None


def mound(tb, ter, tops=None, roads=()):
    """Raise the ground over the tube where it runs in the hill but its side or top stands out of the slope (laptop
    run 3 of the Ticino test, 2026-10-26: the lake side of the Vallone d'Agno vault stood out as a grey hump; the
    DTM there is the slope smeared over a tube that is in rock, and the portal cuttings of the DTM reach 4-8 m into
    the swissTLM3D tube, so the vault stood bare behind the headwalls). From the swissTLM3D portals in, COVER_MIN
    over the shell, then 1:1 down over MOUND_W. Never under a road or track face, nor one square beside a road:
    the terrain is flat between its vertices, a raised one just off the carriageway laid a slope over its edge
    (Mendrisio 2026-12-23, portal at 11373, -15431: 2.8 m of ground over half the road beside it). roads (roads_over): under a
    road that crosses the tube the mound ends ROAD_OVER under it (the cantonal road over the railway in the Biaschina was
    buried for 15 m, ti_0_6, -1849, 47904, 2026-12-25). Returns the number of terrain vertices raised."""
    if tb.box:                              # an underpass has a road over it, not a hill
        return 0
    ok = ~tb.gallery                        # a gallery stands in the open
    if not ok.any():
        return 0
    ext = tb.hw_out + MOUND_W + tb.grow
    xs, ys = tb.P[ok, 0], tb.P[ok, 1]
    c0 = int(max(0, math.floor((xs.min() - ext - ter.x0) / ter.sq)))
    c1 = int(min(ter.n - 1, math.ceil((xs.max() + ext - ter.x0) / ter.sq)))
    r0 = int(max(0, math.floor((ys.min() - ext - ter.y0) / ter.sq)))
    r1 = int(min(ter.n - 1, math.ceil((ys.max() + ext - ter.y0) / ter.sq)))
    R, C = np.mgrid[r0:r1 + 1, c0:c1 + 1]
    R, C = R.ravel(), C.ravel()
    x, y = ter.x0 + C * ter.sq, ter.y0 + R * ter.sq
    s, n, i = tb.local(np.column_stack([x, y]))
    an = np.abs(n)
    # from the swissTLM3D portal in, one square behind the headwall's face: a vertex raised nearer to it made the
    # terrain (and the hole caps) in front of the face slope up into the opening (spikes on the track in the renders)
    k = ok[i] & (an <= ext) & (s >= tb.s[0]) & (s <= tb.s[-1])
    # the terrain is flat between its vertices 1.5 m apart: each vertex takes the highest shell within one square
    near = np.maximum(an - ter.sq, 0.0)
    want = tb.floor[i] + np.nan_to_num(tb.extrados(np.minimum(near, tb.hw_out)), nan=tb.wall) + COVER_MIN \
        - np.maximum(near - tb.hw_out, 0.0)
    if len(roads):
        near = roads[(roads[:, :2] > [x.min() - 9, y.min() - 9]).all(1) & (roads[:, :2] < [x.max() + 9, y.max() + 9]).all(1)]
        if len(near):
            d, j = cKDTree(near[:, :2]).query(np.column_stack([x, y]), k=min(12, len(near)))
            d, j = d.reshape(len(x), -1), j.reshape(len(x), -1)
            z = near[j, 2]                                  # over the vault, not the road in the tube itself
            on = (d < near[j, 3] / 2 + ter.sq) & (z > (tb.floor[i] + LOW_CROWN - LID_LOW)[:, None])
            want = np.minimum(want, np.where(on, z - ROAD_OVER, np.inf).min(1))
    h = ter.h[R, C]
    k &= want > h
    if tops is not None:
        for j in np.where(k & ((an > tb.hw_out) | getattr(tb, "way", False)))[0]:      # over the tube the level's own track goes into it anyway
            for kind in ("road", "rail"):
                # the rails are looked for 2.5 m around already
                off = (0.0,) if kind == "rail" else (0.0, -ter.sq, ter.sq)
                if any(np.isfinite(tops.height(x[j] + a, y[j] + b, kind, want[j], dz=30.0)) for a in off for b in off):
                    k[j] = False
                    break
    R, C, w = R[k], C[k], want[k]
    ter.h[R, C] = w
    ter.q = ter.q.copy() if not ter.q.flags.writeable else ter.q
    ter.q[R, C] = np.clip(np.round((w - ter.z0) / ter.maxh * 65535.0), 0, 65535).astype(np.uint16)
    return int(k.sum())


def clear_floor(tb, ter):
    """Ticino zones: the ground between SINK under the floor and CLEAR over it goes down to SINK under it, inside the tube and
    on the way out of its live portals. holes() opens only the squares that stand CLEAR over the floor: the rest showed as
    patches of grass on the asphalt at the mouths (Taverne, 4840, 8964, 2026-12-25). Whatever ground is close under the floor gets the
    layer of the asphalt: the blades of a lawn 10 cm under it grew through the carriageway at the north portal of the San
    Bernardino (in the game, 2026-12-26). Returns the vertices lowered."""
    if tb.kind != "road":
        return 0
    n = 0
    names = getattr(ter, "layers", [])
    bare = names.index("Asphalt") if "Asphalt" in names else None
    half, reach = tb.cw / 2 + ter.sq, AHEAD[-1]
    for a in range(0, len(tb.P), 200):
        P = tb.P[a:a + 200, :2]
        lo, hi = P.min(0) - half - reach, P.max(0) + half + reach
        c0, r0 = (max(int((lo[k] - o) // ter.sq), 0) for k, o in ((0, ter.x0), (1, ter.y0)))
        c1, r1 = (min(int((hi[k] - o) // ter.sq) + 2, ter.n) for k, o in ((0, ter.x0), (1, ter.y0)))
        if c1 <= c0 or r1 <= r0:
            continue
        R, C = (a.ravel() for a in np.mgrid[r0:r1, c0:c1])
        s, off, i = tb.local(np.column_stack([ter.x0 + C * ter.sq, ter.y0 + R * ter.sq]))
        floor = np.where((s >= tb.s[0]) & (s <= tb.s[-1]), tb.floor[i], np.nan)
        for e, out in ((0, tb.s[0] - s), (1, s - tb.s[-1])):
            if tb.live[e] and tb.ahead[e] is not None:
                k = (out > 0) & (out <= reach)
                floor[k] = np.interp(out[k], AHEAD, tb.ahead[e])
        h = ter.h[R, C]
        lane = (np.abs(off) <= tb.cw / 2) & ((s < tb.s[0]) | (s > tb.s[-1]))
        k = (np.abs(off) <= half) & (h > floor - SINK) & (h <= floor + np.where(lane, LIVE_DZ, CLEAR))
        if bare is not None:
            g = (np.abs(off) <= half) & (h > floor - 1.0) & (h <= floor + np.where(lane, LIVE_DZ, CLEAR))
            g &= ter.lay[R, C] != 255
            ter.lay[R[g], C[g]] = bare
        R, C, w = R[k], C[k], floor[k] - SINK
        ter.h[R, C] = w
        ter.q = ter.q.copy() if not ter.q.flags.writeable else ter.q
        ter.q[R, C] = np.clip(np.floor((w - ter.z0) / ter.maxh * 65535.0), 0, 65535).astype(np.uint16)
        n += int(k.sum())
    return n


def holes(tb, ter):
    """Terrain samples to hole: squares (lower-left sample) meeting the footprint of the tube from the headwall in,
    where the ground stands between the floor + CLEAR and the shell's top. Returns (rows, cols)."""
    ext = tb.hw_out + HEAD_W + tb.grow
    xs, ys = tb.P[:, 0], tb.P[:, 1]
    c0 = int(max(0, math.floor((xs.min() - ext - ter.x0) / ter.sq) - 2))
    c1 = int(min(ter.n - 2, math.ceil((xs.max() + ext - ter.x0) / ter.sq) + 2))
    r0 = int(max(0, math.floor((ys.min() - ext - ter.y0) / ter.sq) - 2))
    r1 = int(min(ter.n - 2, math.ceil((ys.max() + ext - ter.y0) / ter.sq) + 2))
    if c1 <= c0 or r1 <= r0:
        return np.zeros(0, int), np.zeros(0, int)
    R, C = np.mgrid[r0:r1 + 1, c0:c1 + 1]
    R, C = R.ravel(), C.ravel()
    # only the squares along the tube: the box of a long tube (the Ceneri base tunnel from a Lugano zone) held millions
    import shapely
    band = shapely.LineString(tb.P[:, :2]).buffer(ext + 2 * STEP + 3 * ter.sq)
    shapely.prepare(band)
    near = shapely.contains_xy(band, ter.x0 + (C + 0.5) * ter.sq, ter.y0 + (R + 0.5) * ter.sq)
    R, C = R[near], C[near]
    hit = np.zeros(len(R), bool)
    # (in a zone also the squares all under the floor: seen from afar the game draws the ground coarser, and it came up through
    # the carriageway as a green band just inside the mouths: Vedeggio-Cassarate, Gotthard, San Bernardino, 2026-12-26)
    under = np.full(len(R), bool(ZONE) and tb.kind == "road")
    # every square tested on a 4 x 4 grid of points in it
    for u in (0.1, 0.37, 0.63, 0.9):
        for v in (0.1, 0.37, 0.63, 0.9):
            x = ter.x0 + (C + u) * ter.sq
            y = ter.y0 + (R + v) * ter.sq
            s, n, i = tb.local(np.column_stack([x, y]))
            inside = (s >= tb.s[0]) & (s <= tb.s[-1]) & (np.abs(n) <= tb.hw_out + 0.1)
            if not inside.any():
                under[:] = False
                continue
            g = ter.sample(x, y)
            z = g - tb.floor[i]
            top = np.nan_to_num(tb.extrados(np.minimum(np.abs(n), tb.hw_out)), nan=0.0)
            hit |= inside & (z > (0.0 if ZONE and tb.kind == "road" else CLEAR)) & (z < top + 0.3)
            under &= inside & (np.abs(n) <= tb.hw - 0.3) & (z > -2.0) & (z < top + 0.3)
    hit |= under
    return R[hit], C[hit]


def cap(tb, ter, R, C, colours):
    """Triangles (and vertex colours) closing the hole squares outside the tube at the ground's own heights. In a zone also
    over the tube where the ground stands higher than its shell: left open, the hillside ended 1.5 m over the shell with
    nothing under its edge (a white hole beside the cantonal road in the Biaschina, ti_0_6, -1849, 47904, 2026-12-26)."""
    if not len(R):
        return np.zeros((0, 3, 3)), np.zeros((0, 3, 4))
    k = int(round(ter.sq / CAP_RES))
    f = (np.arange(k) + 0.5) / k
    tris, cols = [], []
    for r, c in zip(R, C):
        u, v = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k)
        x = ter.x0 + (c + u) * ter.sq
        y = ter.y0 + (r + v) * ter.sq
        z = square_height(ter, r, c, u, v)
        # the fine cells taken by the tube (from the headwall's face in) are left open
        uc, vc = np.meshgrid(f, f)
        xc, yc = ter.x0 + (c + uc) * ter.sq, ter.y0 + (r + vc) * ter.sq
        s, n, _ = tb.local(np.column_stack([xc.ravel(), yc.ravel()]))
        taken = ((s >= tb.s[0]) & (s <= tb.s[-1]) & (np.abs(n) <= tb.hw_out - 0.05)).reshape(k, k)
        lid = np.zeros_like(taken)
        if ZONE and taken.any():
            sv, nv, i = tb.local(np.column_stack([x.ravel(), y.ravel()]))
            top = np.where((sv >= tb.s[0]) & (sv <= tb.s[-1]), tb.floor[i] + tb.extrados(nv), np.nan).reshape(x.shape)
            behind = ((sv >= tb.s[0]) & (sv <= tb.s[-1])).reshape(x.shape)      # nothing before the face of a portal
            over, corners = z > top, (slice(None, -1), slice(1, None))
            lid = taken & np.any([over[p, q] for p in corners for q in corners], axis=0) \
                & np.all([behind[p, q] for p in corners for q in corners], axis=0)
            on_shell = np.fmax(z, top - 0.02)               # the last cells end on the shell, not in the tube
        col = colours(r, c)
        for a in range(k):
            for b in range(k):
                if taken[a, b] and not lid[a, b]:
                    continue
                h = on_shell if lid[a, b] else z
                p00 = (x[a, b], y[a, b], h[a, b])
                p10 = (x[a, b + 1], y[a, b + 1], h[a, b + 1])
                p01 = (x[a + 1, b], y[a + 1, b], h[a + 1, b])
                p11 = (x[a + 1, b + 1], y[a + 1, b + 1], h[a + 1, b + 1])
                tris += [p00, p10, p11, p00, p11, p01]
                cols += [col] * 6
    T = np.array(tris, np.float64).reshape(-1, 3, 3)
    return up(T), np.array(cols, np.float64).reshape(-1, 3, 4)


def beside(tb, tubes):
    """The other tubes whose box meets the box of tb."""
    def box(t):
        e = t.hw_out + t.grow + STEP
        return t.P[:, :2].min(0) - e, t.P[:, :2].max(0) + e
    lo, hi = box(tb)
    return [ot for ot in tubes if ot is not tb and (box(ot)[0] < hi).all() and (box(ot)[1] > lo).all()]


def square_height(ter, r, c, u, v):
    """Height inside the terrain square (r, c) at fractions (u along x, v along y): the two triangles of the square
    split from its lower-left to its upper-right corner, as the game splits them (when not, the cap is off by the
    difference of the two splits, a few cm on a slope)."""
    h00, h10 = ter.h[r, c], ter.h[r, c + 1]
    h01, h11 = ter.h[r + 1, c], ter.h[r + 1, c + 1]
    lower = u >= v
    return np.where(lower, h00 + u * (h10 - h00) + v * (h11 - h10), h00 + v * (h01 - h00) + u * (h11 - h01))


def side_by_side(tubes):
    """Two road tubes beside each other whose cross-sections overlap: the narrower one keeps its outer edge and gives up its inner
    one, down to TWIN_LANE m, then moves out. The cycle way beside the main road at Riazzino is a "4m Strasse" 6.3 m from it: a
    corner of its box, 1 m higher, stood in the right lane (ti_0_2, 929, 20418)."""
    moved = []
    for i, a in enumerate(tubes):
        for b in tubes[i + 1:]:
            if a.kind != "road" or b.kind != "road" or any(a.joined) or any(b.joined):
                continue
            if np.any(a.P[:, :2].min(0) - 20 > b.P[:, :2].max(0)) or np.any(b.P[:, :2].min(0) - 20 > a.P[:, :2].max(0)):
                continue
            small, big = (a, b) if a.cw < b.cw else (b, a)
            s, n, k = big.local(small.P[:, :2])
            near = (s >= big.s[0] - 2.0) & (s <= big.s[-1] + 2.0) & (np.abs(small.P[:, 2] - big.P[k, 2]) < 3.0) & \
                (np.abs(np.sum(small.T[:, :2] * big.T[k][:, :2], axis=1)) > 0.9)
            if not near.any():
                continue
            lack = small.hw + big.hw + TWIN_GAP - float(np.abs(n[near]).min())
            if lack < 0.1 or lack > small.cw:               # more: one road measured twice
                continue
            out = np.sign(np.median(n[near])) * big.N[k]
            slim = float(np.clip(small.cw - TWIN_LANE, 0.0, lack))
            small.P[:, :2] += out[:, :2] * (lack - slim / 2)
            small.half = small.half - slim / 2
            small.cw -= slim
            small.hw = small.cw / 2 + WALK
            small.hw_out = small.hw + small.shell
            small.turn()
            moved.append(small)
            print("tunnels: %s at %s stands %.1f m in the tube beside it: %.1f m wide, moved %.1f m" % (
                small.props.get("OBJEKTART"), small.P[len(small.P) // 2, :2].round().tolist(), lack, small.cw, lack - slim / 2), flush=True)
    return moved


def passing(rows, core):
    """The numbers of the lines of chain() that cross a zone (core x0, y0, x1, y1) with no portal in it: a tunnel longer
    than a zone is built by the zones of its portals, each keeps only its own core, and the zone in the middle had
    nothing (7.7 km of the Gotthard road tunnel, 8 km of the Ceneri base tunnel). A line longer than PASS_MAX stays out
    (the Gotthard base tunnel, 57 km, has only one portal in the map)."""
    ends, long = {}, set()
    for _, _, Q, joined, group in rows:
        ends.setdefault(group, []).extend(Q[-e, :2] for e in (0, 1) if not joined[e])
        if np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1).sum() > PASS_MAX:
            long.add(group)
    x0, y0, x1, y1 = core
    out = set()
    for k, (_, _, Q, _, group) in enumerate(rows):
        s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(Q[:, :2], axis=0), axis=1))]
        if group in long or s[-1] == 0:
            continue
        t = np.arange(0.0, s[-1], 10.0)
        x, y = np.interp(t, s, Q[:, 0]), np.interp(t, s, Q[:, 1])
        if not ((x >= x0) & (x < x1) & (y >= y0) & (y < y1)).any():
            continue
        if not any(x0 - PASS_PAD <= e[0] <= x1 + PASS_PAD and y0 - PASS_PAD <= e[1] <= y1 + PASS_PAD for e in ends[group]):
            out.add(k)
    return out


def ground_colours(root, ter):
    """The colours of the terrain's own maps (steep_skin.BaseColours: layers, rows, columns), None where they cannot be read."""
    sys.path.insert(0, HERE)
    try:
        import steep_skin
        names = json.load(open(os.path.join(root, "levels", LEVEL_NAME, "theTerrain.terrain.json")))["materials"]
        return steep_skin.BaseColours(bng.LevelFiles(root), f"levels/{LEVEL_NAME}", names, ter.n)
    except Exception as e:
        print("tunnels: terrain colours not read:", e, flush=True)
        return None


def tunnels_step(root, report=None):
    t0 = time.time()
    lv = os.path.join(root, "levels", LEVEL_NAME)
    ter = Terrain(lv)
    cand = []
    rows = [r for r in chain(lines()) if len(r[2]) > 1]
    through = passing(rows, ZONE["core_local"]) if ZONE else set()
    for k, (kind, props, Q, joined, group) in enumerate(rows):
        if k not in through and not (ter.inside(*Q[0, :2]) or ter.inside(*Q[-1, :2])):
            continue
        cand.append(Tube(kind, props, Q, joined, group))
        cand[-1].through = k in through
    res = {"candidates": len(cand), "tunnels": 0, "km": 0.0, "portals": 0, "holes": 0, "cap_triangles": 0,
           "cut_triangles": 0, "forest_removed": 0, "lights": 0, "ai_roads": 0, "list": []}
    if not cand:
        print("tunnels: none in the level", flush=True)
        return res
    if ZONE:
        res["branches"] = branches(cand)
    ends = np.array([tb.P[i, :2] for tb in cand for i in (0, -1)])
    tops = Tops(lv, ends)
    outside = Outside.load()
    for tb in cand:
        tb.ease(outside)
        if ZONE:
            tb.trim(outside)
        tb.join(tops)
        if ZONE:
            tb.room(tops)
    if ZONE:
        side_by_side(cand)
    # a line is built when it or a line it meets (a branch, the tube a branch opens into) has a live portal
    live_groups = {tb.group for tb in cand if any(tb.live)}
    tubes = [tb for tb in cand if tb.through or any(tb.live) or (any(tb.joined) and tb.group in live_groups)]
    roads = roads_over(lv) if ZONE else np.zeros((0, 4))
    for tb in tubes:
        tb.under(ter, roads)
        if ZONE:
            tb.under_roads(roads, ter)
    shallow = []
    for tb in tubes:                                        # small underpasses that would spoil a road
        if not tb.box:
            continue
        ends = [(tb.P[i], tb.T[i]) for i, e in ((0, 0), (-1, 1)) if tb.live[e]]
        why = "%.1f m too high for the road over it" % tb.sticks if tb.sticks > BOX_STICKS else \
            "a portal on another road" if outside and any(outside.across(p, t, tb.hw_out) for p, t in ends) else None
        dead = sum(tb.live) == 1 and not any(tb.joined) and not getattr(tb, "through", False)
        if dead and why is None:                            # a garage or a cellar: a concrete box into the edge of the road over it
            why = "one end leads nowhere"
        low = street_through(tb, roads)
        if low is not None:
            why = "a street crosses it %.1f m over its floor" % low
        if why is None:
            continue
        small = low is not None or (tb.cw < BOX_SMALL or dead and tb.cw <= BOX_SMALL + 0.1) and not any(tb.joined)
        if small:
            shallow.append(tb)
        print("tunnels: underpass at %s, %.1f m wide, %s: %s" % (tb.P[len(tb.P) // 2, :2].round().tolist(), tb.cw, why,
                                                                "not built" if small else "built all the same"), flush=True)
    tubes = [tb for tb in tubes if tb not in shallow]
    res["shallow"] = len(shallow)
    print("tunnels: %d lines, %d with a live portal or passing (%.0f s)" % (len(cand), len(tubes), time.time() - t0), flush=True)
    twin_heads(tubes)
    if ZONE:
        low_heads(tubes, roads)
        heads_beside_roads(tubes, roads)
    if not tubes:                                       # lines in the zone, none joins a road or track (ti_m2_3)
        return res
    mats = materials()
    import tunnel_interior
    tunnel_interior.write(lv, tubes)
    mats += tunnel_interior.materials(tubes)
    bng.write_materials(os.path.join(lv, "art", "shapes", "tunnels", "main.materials.json"), mats)
    if any(tb.kind != "road" for tb in tubes) and not os.path.exists(os.path.join(lv, "art", "shapes", "railway", "main.materials.json")):
        import railway
        os.makedirs(os.path.join(lv, "art", "shapes", "railway"), exist_ok=True)
        railway.write_materials(lv)
    base = ground_colours(root, ter)

    def colours(r, c):
        import steep_skin
        if base is None:                       # no colour maps: a neutral earth
            return np.array([0.5, 0.45, 0.38, 1.0])
        return np.r_[steep_skin.earth_colour(base(np.array([ter.lay[r, c]]), np.array([r]), np.array([c]))[0][None])[0], 1.0]
    items, hole_sq, volumes = [], [], []
    shp_dir = os.path.join(lv, "art", "shapes", "tunnels")
    os.makedirs(shp_dir, exist_ok=True)
    for k, tb in enumerate(tubes):
        tb.look_out(ter)
        res["mound_vertices"] = res.get("mound_vertices", 0) + mound(tb, ter, tops, roads)
        parts = build_tube(tb, mats, ter)
        if any(ot is not tb and ot.group == tb.group for ot in tubes):
            res["junction_cut_triangles"] = res.get("junction_cut_triangles", 0) + open_junction(tb, parts, tubes)
        if ZONE:
            res["floor_cleared"] = res.get("floor_cleared", 0) + clear_floor(tb, ter)
        R, C = holes(tb, ter)
        capT, capC = cap(tb, ter, R, C, colours)
        mates = beside(tb, tubes) if ZONE and len(capT) else []
        if mates:                                           # the ground closed round a branch stood across the tube it opens into
            X = carve(np.concatenate([capT, capC], 2), mates, margin=-0.15)[0]
            capT, capC = X[:, :, :3], X[:, :, 3:]
        origin = np.r_[tb.P[len(tb.P) // 2, :2], 0.0]
        mb = bng.MeshBuilder()
        for m, V, uv, nr in getattr(tb, "plates", ()):       # the signs, with the pictures on them
            mb.add(m, V, uvs=uv, normals=nr)
        for m, T in parts.items():
            V = T.reshape(-1, 3)
            uv = bng.box_uvs_soup(V, 2.0) if m in ("mp_tunnel_wall", "mp_tunnel_portal", "mp_tunnel_walk", "mp_tunnel_panel") \
                else V[:, :2] / 4.0
            mb.add(m, V, uvs=uv, normals=bng.flat_normals_soup(V))
        if len(capT):
            V = capT.reshape(-1, 3)
            mb.add("mp_steep_bank", V, uvs=V[:, :2] / 6.0, colors=capC.reshape(-1, 4))
        name = f"tunnel_{k:03d}"
        mb.write_dae(os.path.join(shp_dir, name + ".dae"), name=name, origin=origin)
        items.append(dict(bng.tsstatic(f"{L}/art/shapes/tunnels/{name}.dae", origin, collision=True), __parent="tunnels"))
        # lights under the vault
        for si in np.arange(tb.s[1] + LIGHT_STEP / 2, tb.s[-2], LIGHT_STEP):
            i = int(np.searchsorted(tb.s, si))
            p = tb.frame(i, 0.0, tb.crown - 0.4)
            items.append(tunnel_light(p))
            res["lights"] += 1
        hole_sq.append((R, C))
        volumes.append(tb)
        res["tunnels"] += 1
        res["km"] += tb.length / 1000
        res["portals"] += sum(tb.live)
        res["holes"] += len(R)
        res["cap_triangles"] += len(capT)
        res["list"].append({"name": tb.props.get("NAME") or "", "kind": tb.props.get("OBJEKTART"), "length_m": round(tb.length),
                            "live": tb.live, "from": tb.P[1, :2].round(1).tolist(), "to": tb.P[-2, :2].round(1).tolist(),
                            "holes": len(R)})
        if tb.kind == "road":
            if any(tb.room_at):
                ai_aside(tb, lv)
            items.append(ai_road(tb, lv))
            res["ai_roads"] += 1
    # the terrain: holes
    for R, C in hole_sq:
        ter.lay[R, C] = 255
    ter.save()
    # the meshes in the way and the forest
    plan = lid_plan(lv, volumes) if ZONE else None          # read before the cut: what the roads over the tubes had
    res["cut_triangles"] = cut_meshes(lv, volumes, ter, hole_sq)
    if ZONE:
        lid = lids(lv, plan, ter)
        res["lids"], res["lid_m2"] = len(lid), round(sum(a for _, a in lid), 1)
        items += [o for o, _ in lid]
    res["forest_removed"] = cut_forest(lv, volumes, ter)
    # the scene
    g = os.path.join(lv, "main", "MissionGroup", "tunnels")
    os.makedirs(g, exist_ok=True)
    with open(os.path.join(g, "items.level.json"), "w") as f:
        for o in items:
            f.write(json.dumps(o, separators=(",", ":")) + "\n")
    mg = os.path.join(lv, "main", "MissionGroup", "items.level.json")
    groups = read_items(mg)
    if not any(o.get("name") == "tunnels" for o in groups):
        groups.append({"name": "tunnels", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "MissionGroup"})
        with open(mg + ".part", "w") as f:              # a new file: the level may be a hard-linked copy
            for o in groups:
                f.write(json.dumps(o, separators=(",", ":")) + "\n")
        os.replace(mg + ".part", mg)
    res["km"] = round(res["km"], 2)
    res["seconds"] = round(time.time() - t0)
    print("tunnels:", {k: v for k, v in res.items() if k != "list"}, flush=True)
    for t in res["list"]:
        print("  ", t, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(res, open(report, "w"), indent=1)
    return res


def materials():
    return [italy_mats.material("mp_tunnel_wall", "m_concrete_old", "CONCRETE", base_color=[0.78, 0.77, 0.74, 1]),
            italy_mats.material("mp_tunnel_portal", "m_concrete_old", "CONCRETE", base_color=[0.86, 0.85, 0.82, 1]),
            bng.material("mp_tunnel_panel", base_color=[0.80, 0.80, 0.75, 1], roughness=0.45, ground_type="CONCRETE"),
            italy_mats.material("mp_tunnel_walk", "m_concrete_old", "CONCRETE", base_color=[0.70, 0.70, 0.68, 1]),
            bng.material("mp_tunnel_lamp", base_color=[1.0, 0.86, 0.62, 1], roughness=0.4,
                         detail={"emissiveFactor": [1.0, 0.82, 0.55], "instanceEmissive": True})]


def tunnel_light(p):
    return {"class": "SpotLight", "persistentId": bng.pid(), "position": [float(v) for v in p],
            "rotationMatrix": [1, 0, 0, 0, 0, -1, 0, 1, 0], "range": 14.0, "innerAngle": 110.0, "outerAngle": 150.0,
            "intensity": 1200.0, "intensityUnit": "lm", "brightness": 0.24, "color": [1.0, 0.78, 0.5, 1.0],
            "castShadows": False, "isEnabled": True, "__parent": "tunnels"}


def ai_road(tb, lv):
    """A DecalRoad along the carriageway, its ends on the nearest AI road ends at the portals."""
    idx = np.unique(np.r_[np.arange(1, len(tb.s) - 1, max(1, int(10 / STEP))), len(tb.s) - 2])
    for e in (0, 1):                    # a tube moved beside a road (room): the traffic goes over to its middle in 10 m
        if tb.room_at[e] and len(idx) > 3:
            idx = idx[1:] if e == 0 else idx[:-1]
    nodes = [[float(tb.P[i, 0]), float(tb.P[i, 1]), float(tb.floor[i]), float(tb.cw)] for i in idx]
    ends = []
    for o in read_items(os.path.join(lv, "main", "MissionGroup", "AIRoads", "items.level.json")):
        if o.get("class") == "DecalRoad" and o.get("nodes"):
            ends += [o["nodes"][0][:3], o["nodes"][-1][:3]]
    if ends:
        E = np.array(ends)
        tree = cKDTree(E[:, :2])
        for j in (0, -1):
            d, k = tree.query(nodes[j][:2], k=min(12, len(E)))
            d, k = np.atleast_1d(d), np.atleast_1d(k)       # at the height of the portal: a street 15 m over a closed end is none
            ok = np.flatnonzero((d < 15.0) & (np.abs(E[k, 2] - nodes[j][2]) < LINK_DZ + 0.15 * d))
            if len(ok):
                k = k[ok[0]]
                nodes.insert(0 if j == 0 else len(nodes), [float(E[k, 0]), float(E[k, 1]), float(E[k, 2]), float(tb.cw)])
    art = tb.props.get("OBJEKTART", "")
    out = {"name": "tunnel_" + re.sub(r"\W+", "_", tb.props.get("NAME") or art).strip("_").lower(), "class": "DecalRoad",
           "persistentId": bng.pid(), "position": nodes[0][:3], "drivability": DRIVABILITY.get(art, 1),
           "improvedSpline": True, "material": "road_invisible", "nodes": nodes,
           "speedLimit": 27.78 if art == "Autobahn" else 13.89 if tb.cw < 5 else 22.22,
           "autoLanes": False, "lanesLeft": 1, "lanesRight": 1, "__parent": "tunnels"}
    if tb.one_way:                      # v3.8: up to v3.7 the traffic met itself in the one-way tubes
        out.update(oneWay=True, lanesLeft=0, lanesRight=2 if tb.cw >= 6.5 else 1)
    return out


def ai_aside(tb, lv, reach=30.0):
    """The AI road that comes to a portal moved beside another road (room) goes over to the middle of the tube with it: it
    ended on the line of the survey, in the jamb of the opening."""
    path = os.path.join(lv, "main", "MissionGroup", "AIRoads", "items.level.json")
    rows, n = read_items(path), 0
    for e, i in ((0, 0), (1, -1)):
        if not tb.room_at[e]:
            continue
        a, w = tb.room_at[e]
        p, nrm, t = tb.P[i], tb.N[i], tb.T[i] * (-1 if e == 0 else 1)
        for o in rows:
            nodes = np.array(o.get("nodes") or np.zeros((0, 4)), np.float64)
            if o.get("class") != "DecalRoad" or len(nodes) < 2:
                continue
            for end in (0, -1):
                d = nodes[end, :2] - p[:2]
                if np.hypot(*d) > abs(a) + 4.0 or abs(nodes[end, 2] - p[2]) > LINK_DZ or abs(d @ nrm) < 0.5:
                    continue
                q = nodes if end == 0 else nodes[::-1]
                s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q[:, :2], axis=0), axis=1))]
                if ((q[1, :2] - q[0, :2]) @ t) / max(s[1], 1e-6) < 0.8:      # not the road on the way out
                    continue
                u = np.clip(1 - s / reach, 0, 1)
                u = u * u * (3 - 2 * u)
                q[:, :2] -= nrm * (d @ nrm) * u[:, None]
                q[:, 3] = np.where(u > 0, np.minimum(q[:, 3], w + (q[:, 3] - w) * (1 - u)), q[:, 3])
                nodes = q if end == 0 else q[::-1]
                o["nodes"] = [[float(v) for v in r] for r in nodes]
                if "position" in o:
                    o["position"] = o["nodes"][0][:3]
                n += 1
                break
    if n:
        with open(path + ".part", "w") as f:
            for o in rows:
                f.write(json.dumps(o, separators=(",", ":")) + "\n")
        os.replace(path + ".part", path)
    return n


def in_volume(tb, P, margin=0.05, front=True, clear=False):
    """Points (k, 3) inside the tube's body (shell included) from its headwalls in; front: and in the way before them.
    clear: only between the walls and under the vault, not in the shell."""
    s, n, i = tb.local(P[:, :2])
    z = P[:, 2] - tb.floor[i]
    top = np.nan_to_num(tb.extrados(np.minimum(np.abs(n), tb.hw_out)), nan=-1.0)
    body = (s >= tb.s[0]) & (s <= tb.s[-1]) & (np.abs(n) <= tb.hw_out + margin) & (z > -0.7) & (z < top + margin)
    # in front of a live portal: the opening's clearance, APPROACH m out (a bank or skin standing in the way)
    vault = tb.wall + (tb.crown - tb.wall) * tb.arch(n / tb.hw)
    out = np.zeros(len(P), bool)
    for e, live in enumerate(tb.live):
        if live:
            a = (s < tb.s[0]) & (s >= tb.s[0] - APPROACH) if e == 0 else (s > tb.s[-1]) & (s <= tb.s[-1] + APPROACH)
            out |= a
            if a.any() and tb.ahead[e] is not None:         # over the road there: one that climbs from the portal was cut away
                z[a] = P[a, 2] - np.interp(tb.s[0] - s[a] if e == 0 else s[a] - tb.s[-1], AHEAD, tb.ahead[e])
    if clear:
        return body & (np.abs(n) <= tb.hw) & (z < vault)
    if not front:
        return body
    return body | (out & (np.abs(n) <= tb.hw) & (z > CLEAR + 0.15) & (z < vault))


def way_in(tb, P, front=3.0):
    """Points (k, 3) in the clear space of the way: between the walls, under the ceiling, front m out of the live portals too."""
    s, n, i = tb.local(P[:, :2])
    z = P[:, 2] - tb.floor[i]
    a, b = tb.s[0] - front * tb.live[0], tb.s[-1] + front * tb.live[1]
    return (s >= a) & (s <= b) & (np.abs(n) < tb.hw) & (z > 0.02) & (z < tb.crown - 0.05)


def cut_meshes(lv, tubes, ter, hole_sq):
    """Triangles of the skin, the walls and the fences inside a tube, and of the skin over a hole, taken out."""
    holes = set()
    for R, C in hole_sq:
        holes.update(zip(R.tolist(), C.tolist()))
    boxes = []
    for tb in tubes:
        e = tb.hw_out + tb.grow + HEAD_W + APPROACH + 2
        boxes.append((tb.P[:, 0].min() - e, tb.P[:, 1].min() - e, tb.P[:, 0].max() + e, tb.P[:, 1].max() + e))
    near = cKDTree(np.concatenate([tb.P[:, :2] for tb in tubes]))
    places = {}                                          # {shape: where it stands}
    for _, o, path in find_shapes(lv, CUT_GROUPS + (("railway", "Water") if ZONE else ())):
        if not os.path.exists(path):
            continue
        pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
        if pos.any() and near.query(pos[:2], distance_upper_bound=SHAPE_REACH)[0] == np.inf:
            continue
        places.setdefault(path, []).append(pos)

    def cut(path):
        return sum(cut_at(path, pos) for pos in places[path])

    def cut_at(path, pos):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        skin = "terrain_skin" in path
        rail = "/shapes/railway/" in path.replace(os.sep, "/")
        front = "/shapes/roads/road_" not in path.replace(os.sep, "/")       # another road over the way out stays whole (v3.8)

        def drop(mat, T, pos=pos, skin=skin):
            c = T.mean(1) + pos
            d = np.zeros(len(T), bool)
            if rail and not mat.startswith(BALLAST):
                return d
            for (x0, y0, x1, y1), tb in zip(boxes, tubes):
                if rail and not tb.box and (not ZONE or tb.kind == "rail"):
                    continue
                m = (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)
                if not m.any():
                    continue
                if rail:                                    # only what hangs into the way, not the bed over the slab
                    for f in (0.0, 0.5, 1.0):
                        for k in range(3):
                            d[m] |= way_in(tb, f * T[m, k] + (1 - f) * T[m].mean(1) + pos)
                    continue
                # the paving of a road whose edge only leans on the shell stays: without it a hole beside the portal (the road
                # along the Furka gallery, ti_m2_9 -16338, 73830; the link over Mappo-Morettina, ti_m1_2 -6858, 18991)
                clear = bool(ZONE) and not front
                for k in range(3):
                    d[m] |= in_volume(tb, T[m, k] + pos, front=front, clear=clear)
                    d[m] |= in_volume(tb, 0.7 * T[m, k] + 0.3 * T[m].mean(1) + pos, front=front, clear=clear)
                d[m] |= in_volume(tb, c[m], front=front, clear=clear)
                if ZONE and not front and any(tb.room_at):
                    # the mesh between two roads at different heights falls into the way out: only its steep faces go
                    nz = np.cross(T[m, 1] - T[m, 0], T[m, 2] - T[m, 0])
                    steep = np.abs(nz[:, 2]) < 0.8 * np.linalg.norm(nz, axis=1)
                    d[m] |= steep & (in_volume(tb, c[m]) | np.any([in_volume(tb, T[m, k] + pos) for k in range(3)], axis=0))
                if skin and holes:
                    r = np.floor((c[m, 1] - ter.y0) / ter.sq).astype(int)
                    cc = np.floor((c[m, 0] - ter.x0) / ter.sq).astype(int)
                    d[np.where(m)[0][[(a, b) in holes for a, b in zip(r, cc)]]] = True
            return d
        new, n = dae_drop(text, drop)
        if n:
            tmp = path + ".part"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(new)
            os.replace(tmp, path)
        return n
    import tilepool
    n = list(tilepool.pmap(cut, list(places), tilepool.workers(), chunksize=4, label="tunnels, cut meshes"))
    drop_empty(lv, [p for p, k in zip(places, n) if k])
    return sum(n)


def drop_empty(lv, paths):
    """The objects of the shapes of paths with no triangle left, and those shapes, go: one empty shape (a traffic island in a portal,
    ti_1_2) stopped the steps lod and perf_collision for the whole zone."""
    gone = {p for p in paths if not re.search(r'<triangles [^>]*count="[1-9]', open(p, encoding="utf-8").read())}
    if not gone:
        return
    for dp, _, fs in os.walk(os.path.join(lv, "main", "MissionGroup")):
        if "items.level.json" not in fs:
            continue
        f = os.path.join(dp, "items.level.json")
        rows = read_items(f)
        keep = [o for o in rows if not (o.get("shapeName", "").startswith("/levels/")
                                        and os.path.join(lv, *o["shapeName"].split("/")[3:]) in gone)]
        if len(keep) < len(rows):
            with open(f + ".part", "w", encoding="utf-8") as g:
                g.writelines(json.dumps(o) + "\n" for o in keep)
            os.replace(f + ".part", f)
    for p in gone:
        os.remove(p)
    print("tunnels: %d shapes with nothing left taken out" % len(gone), flush=True)


def lid_area(tb, line):
    """(the strip of a road over a tube, its line, the tube's own footprint), or None. line: its AI road, [(x, y, z, width)].
    Only where it runs over the shell and its headwalls, or in front of a portal beside the way out."""
    import shapely
    N = np.asarray(line, np.float64)
    d = np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1)
    N = N[np.r_[True, d > 1e-3]]
    if len(N) < 2:
        return None
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1))]
    q = np.unique(np.r_[np.arange(0.0, s[-1], 1.0), s[-1]])
    A = np.stack([np.interp(q, s, N[:, k]) for k in range(4)], 1)
    ts, tn, i = tb.local(A[:, :2])
    up = A[:, 2] - tb.floor[i] - tb.crown - tb.shell
    ok = (up > -LID_LOW) & (up < LID_HIGH) & (np.abs(tn) < tb.hw_out + HEAD_W + A[:, 3] / 2) & \
        (ts > tb.s[0] - LID_FRONT - A[:, 3] / 2) & (ts < tb.s[-1] + LID_FRONT + A[:, 3] / 2)
    if ok.sum() < 2:
        return None
    T = np.gradient(A[:, :2], axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    side = np.column_stack([-T[:, 1], T[:, 0]]) * A[:, 3:4] / 2
    L, R = A[:, :2] + side, A[:, :2] - side
    band = shapely.union_all([shapely.MultiPoint(np.array([L[k], L[k + 1], R[k + 1], R[k]])).convex_hull
                              for k in np.flatnonzero(ok[:-1] & ok[1:])])

    def quad(rows):
        return shapely.Polygon([tb.frame(st, n, 0.0)[:2] + tb.T[st] * a for st, n, a in rows])
    m, body, b = len(tb.s), [], tb.hw_out + HEAD_W + 2.0
    for k in range(m - 1):                                  # and beside it: the ground there falls to the mouth
        a = 0.03 if k == 0 else 0.0, -0.03 if k == m - 2 else 0.0
        body.append(quad([(k, -b, a[0]), (k + 1, -b, a[1]), (k + 1, b, a[1]), (k, b, a[0])]))
    over = shapely.union_all([shapely.make_valid(b) for b in body])
    for e, (st, way) in enumerate(((0, 1), (m - 1, -1))):
        if not tb.live[e]:
            continue
        # in front: outside the walls of the way out only, never over it
        a = tb.cw / 2 + 0.3
        for g in (1, -1):
            body.append(quad([(st, g * a, way * 0.03), (st, g * a, -way * LID_FRONT), (st, g * b, -way * LID_FRONT), (st, g * b, way * 0.03)]))
    body = shapely.union_all([shapely.make_valid(b) for b in body])
    return shapely.intersection(band, body), A, over


def lid_plan(lv, tubes):
    """The strips of road that may need a lid: [(tube number, tube, road name, strip, its line)]. A strip also has what the
    cut takes of the same paving beside the AI road, over the tube (the corner of a junction)."""
    import shapely
    ai = [o for o in read_items(os.path.join(lv, "main", "MissionGroup", "AIRoads", "items.level.json"))
          if o.get("class") == "DecalRoad" and len(o.get("nodes") or ()) > 1]
    boxes = np.array([np.r_[o_[:, :2].min(0), o_[:, :2].max(0)] for o_ in (np.array(o["nodes"], float) for o in ai)])
    todo = []
    for k, tb in enumerate(tubes if ai else ()):
        r = tb.hw_out + tb.grow + HEAD_W + LID_FRONT + 8.0
        lo, hi = tb.P[:, :2].min(0) - r, tb.P[:, :2].max(0) + r
        for j in np.flatnonzero((boxes[:, :2] < hi).all(1) & (boxes[:, 2:] > lo).all(1)):
            hit = lid_area(tb, ai[j]["nodes"])
            if hit is not None and not hit[0].is_empty and hit[0].area > 0.3:
                todo.append((k, tb, ai[j].get("name", ""), *hit))
    if not todo:
        return []
    F = up_faces(lv, shapely.union_all([t[3] for t in todo]), 0.02)
    out = []
    for k, tb, name, area, A, over in todo:
        more = shapely.intersection(shapely.intersection(high_faces(tb, F), over), area.buffer(LID_BESIDE))
        out.append((k, tb, name, area, more, A))
    return out


def high_faces(tb, F):
    """The ground plan (shapely) of the faces F that reach up to a road over the tube, the steep ones too."""
    import shapely
    s, n, i = tb.local(F.mean(1)[:, :2])
    top, z = tb.floor[i] + tb.crown + tb.shell, F[:, :, 2].max(1)
    t = F[(np.abs(n) < tb.hw_out + HEAD_W + 6) & (s > tb.s[0] - 4) & (s < tb.s[-1] + 4) & (z > top - LID_LOW) & (z < top + LID_HIGH + 1.0)]
    return shapely.union_all(shapely.buffer(shapely.polygons(t[:, :, :2]), 0.01))


def lids(lv, todo, ter):
    """A road over a tube or beside its mouth keeps its width (Lugano Nord, 2026-12-25). Where two roads at different heights
    meet in one polygon the mesh of the upper one falls to the lower one: cut_meshes takes those faces out of the tube, and
    under them came the roof of the tube, 1.7 m lower. What is missing of the AI road's width there is paved at the
    road's height, with a wall down to the shell (over the headwall: the headwall goes on up to the road).
    Returns [(TSStatic, m2)]."""
    import shapely
    if not todo:
        return []
    every = up_faces(lv, shapely.union_all([t[3] for t in todo]), 0.02)
    nz = np.cross(every[:, 1] - every[:, 0], every[:, 2] - every[:, 0])
    F = every[nz[:, 2] > 0.9 * np.linalg.norm(nz, axis=1)]
    out, done = [], None
    for k, tb, name, area, more, A in todo:
        area = shapely.union(area, shapely.difference(more, high_faces(tb, every)))     # and what the cut took beside it
        line = shapely.LineString(A[:, :2])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A[:, :2], axis=0), axis=1))]

        def height(xy):
            return np.interp(shapely.line_locate_point(line, shapely.points(xy)), s, A[:, 2])
        # what is left of the road at its height; a face that falls away beside it is none
        x0, y0, x1, y1 = area.bounds
        T = F[(F[:, :, 0].max(1) > x0) & (F[:, :, 0].min(1) < x1) & (F[:, :, 1].max(1) > y0) & (F[:, :, 1].min(1) < y1)]
        if len(T):
            xy = T[:, :, :2].reshape(-1, 2)
            far = np.maximum(shapely.distance(line, shapely.points(xy)) - np.interp(shapely.line_locate_point(
                line, shapely.points(xy)), s, A[:, 3]) / 2, 0.0)
            T = T[(np.abs(T[:, :, 2].ravel() - height(xy)) < LID_SLOPE + 0.06 * far).reshape(-1, 3).all(1)]
        if not len(T):                                      # a road that is not there at all (a bridge of its own, a path)
            continue
        there = shapely.union_all(shapely.buffer(shapely.polygons(T[:, :, :2]), 0.01))
        gap = shapely.difference(area, there).buffer(-0.1).buffer(0.1, join_style="mitre")
        gap = gap if done is None else shapely.difference(gap, done)
        parts = [g for g in shapely.get_parts(gap) if g.geom_type == "Polygon" and g.area > 0.3 and g.distance(there) < 0.2]
        if not parts:
            continue
        near = np.unique(T.reshape(-1, 3), axis=0)
        off = near[:, 2] - height(near[:, :2])
        tree = cKDTree(near[:, :2])

        def surface(xy):
            """The height of the line there, and the crossfall of the mesh beside it at its edge."""
            d, j = tree.query(xy, k=min(4, len(near)))
            d, j = d.reshape(len(xy), -1), j.reshape(len(xy), -1)
            w = 1 / np.maximum(d, 0.02) ** 2
            return height(xy) + (off[j] * w).sum(1) / (w.sum(1) + 0.25)
        slab, wall = [], []
        for g in shapely.get_parts(shapely.segmentize(parts, 0.8)):      # (a polygon that touches itself comes back in parts)
            for t in shapely.get_parts(shapely.constrained_delaunay_triangles(g)):
                xy = shapely.get_coordinates(t)[:3]
                slab.append(np.column_stack([xy, surface(xy)]))
            for ring in (g.exterior, *g.interiors):
                xy = shapely.get_coordinates(ring)
                z = surface(xy)
                mid = shapely.points((xy[1:] + xy[:-1]) / 2)
                for a in np.flatnonzero(shapely.distance(mid, there) > 0.12):       # an open edge
                    foot = [lid_foot(tb, ter, xy[b]) for b in (a, a + 1)]
                    p, q = np.r_[xy[a], z[a]], np.r_[xy[a + 1], z[a + 1]]
                    p2, q2 = np.r_[xy[a], min(foot[0], z[a] - 0.3)], np.r_[xy[a + 1], min(foot[1], z[a + 1] - 0.3)]
                    wall += [[p, q, q2], [p, q2, p2], [p, q2, q], [p, p2, q2]]
        done = shapely.union_all(parts + ([] if done is None else [done]))
        slab = up(np.array(slab))
        origin = np.r_[slab.reshape(-1, 3)[:, :2].mean(0), 0.0]
        mb = bng.MeshBuilder()
        for m, X in (("mp_road_asphalt", slab), ("mp_tunnel_portal", np.array(wall, np.float64).reshape(-1, 3, 3))):
            if len(X):
                V = X.reshape(-1, 3)
                mb.add(m, V, uvs=V[:, :2] / 4.0 if m == "mp_road_asphalt" else bng.box_uvs_soup(V, 2.0), normals=bng.flat_normals_soup(V))
        shape = f"lid_{k:03d}_{len(out):03d}"
        mb.write_dae(os.path.join(lv, "art", "shapes", "tunnels", shape + ".dae"), name=shape, origin=origin)
        m2 = sum(g.area for g in parts)
        print("tunnels: %s over the tube %d at %s: %.1f m2 of its width paved" % (name, k, origin[:2].round().tolist(), m2), flush=True)
        out.append((dict(bng.tsstatic(f"{L}/art/shapes/tunnels/{shape}.dae", origin, collision=True), __parent="tunnels"), m2))
    return out


def lid_foot(tb, ter, xy):
    """How far down the wall under the open edge of a lid goes: into the shell, or into the ground beside it."""
    s, n, i = (v[0] for v in tb.local(np.asarray(xy, np.float64)[None]))
    if tb.s[0] <= s <= tb.s[-1] and abs(n) <= tb.hw_out:
        return float(tb.floor[i] + tb.extrados(abs(n)) - 0.1)
    g = float(ter.sample(xy[:1], xy[1:2])[0])
    return min(g, float(tb.floor[i]) + (tb.crown if tb.s[0] <= s <= tb.s[-1] else 0.0)) - FOOT     # in front: down to the way out


def up_faces(lv, area, steep=0.9):
    """The upward faces (k, 3, 3) of the roads and bridges near an area (shapely); steep: the least z of their normal."""
    import shapely
    x0, y0, x1, y1 = area.bounds
    out = []
    for group in ("roads", "bridges"):
        for _, o, path in group_shapes(lv, group):
            if o.get("collisionType") == "None" or not os.path.exists(path):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if pos.any() and shapely.distance(shapely.Point(pos[:2]), area) > SHAPE_REACH:
                continue
            for parts in dae_triangles(open(path, encoding="utf-8").read()).values():
                for _, T in parts:
                    T = T + pos
                    c = T.mean(1)
                    T = T[(c[:, 0] > x0 - 9) & (c[:, 0] < x1 + 9) & (c[:, 1] > y0 - 9) & (c[:, 1] < y1 + 9)]
                    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                    T = T[nz[:, 2] > steep * np.linalg.norm(nz, axis=1)]
                    if len(T):
                        out.append(T)
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def cut_forest(lv, tubes, ter):
    """Forest items standing in a tube's footprint where the ground was lower than its shell."""
    removed = 0
    fdir = os.path.join(lv, "forest")
    if not os.path.isdir(fdir):
        return 0
    for f in sorted(os.listdir(fdir)):
        if not f.endswith(".forest4.json"):
            continue
        p = os.path.join(fdir, f)
        rows = [json.loads(l) for l in open(p) if l.strip()]
        if not rows:
            continue
        P = np.array([r["pos"] for r in rows], np.float64)
        bad = np.zeros(len(rows), bool)
        for tb in tubes:
            e = tb.hw_out + tb.grow + HEAD_W + 2
            m = (P[:, 0] > tb.P[:, 0].min() - e) & (P[:, 0] < tb.P[:, 0].max() + e) & \
                (P[:, 1] > tb.P[:, 1].min() - e) & (P[:, 1] < tb.P[:, 1].max() + e)
            if not m.any():
                continue
            s, n, i = tb.local(P[m, :2])
            z = P[m, 2] - tb.floor[i]
            top = np.nan_to_num(tb.extrados(np.minimum(np.abs(n), tb.hw_out)), nan=0.0)
            hit = (s >= tb.s[0] - 1) & (s <= tb.s[-1] + 1) & (np.abs(n) <= tb.hw_out + 1.0) & (z < top + 1.0)
            bad[np.where(m)[0][hit]] = True
        if bad.any():
            removed += int(bad.sum())
            tmp = p + ".part"
            with open(tmp, "w") as fo:
                for r, b in zip(rows, bad):
                    if not b:
                        fo.write(json.dumps(r, separators=(",", ":")) + "\n")
            os.replace(tmp, p)
    return removed


if __name__ == "__main__":
    tunnels_step(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.join(DATA, ".."))),
                 report=sys.argv[2] if len(sys.argv) > 2 else None)
