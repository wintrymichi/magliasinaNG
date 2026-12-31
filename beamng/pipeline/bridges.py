"""Bridges of the road and path network (v2.0): decks over the gaps, reviewed one by one.

The DTM is the ground without bridges, so a road that follows it drops into every valley it
crosses. Every swissTLM3D line marked as a bridge (network.BRIDGE) outside the Strada Cantonale
corridor (which keeps its v1.1 surface) gets:
- a deck: the stations of the line at the heights of network_surface.py (no DTM data on a bridge:
  the smooth curve between the two approaches), flat across, as wide as the carriageway;
- a slab SLAB m thick under it, parapets on both sides (road bridges PARAPET m, footbridges RAIL
  m), piers down to the ground every PIER m where the deck is more than PIER_H m above it;
- where the deck is less than LOW m above the ground along the whole span (a culvert, a small
  stream under a road) the sides reach down to the ground instead.
The ground under a bridge is not filled: only where it rises above the underside of the slab is it
lowered to it.
v3.0: two road bridges side by side (the two carriageways of a road, a slip road beside the main one: swissTLM3D draws
a line each) with less than TWIN_GAP m between their decks are one bridge, as they are built: the gap between them is
closed by a deck of the same slab under a median MEDIAN_KERB m high, and no parapet stands along the side where the
other deck is. Up to the v3 test build they were two bridges with the river showing between them (the Via Cantonale
over the Magliasina at the Magliaso roundabout).
v3.1: survey decks. A deck drawn as a strip along the swissTLM3D line is only as wide as the line's carriageway: the
Via Cantonale over the Magliasina at the Magliaso roundabout is one deck about 25 m wide (the main road, the curve
from the west that joins it on the bridge, the sidewalk), and the strip left the river showing through it, parapets
in the middle of the road and the rest of the bridge at the height of the river bed. A bridge marked "deck": "survey"
in ponti.json is built on the outline of the cadastral survey's bridge polygons (SOSF ponte_passerella, drawn from
the aerial photos) that its line runs over; the lines over the same polygons are one deck. Its top is the plane of
the swissSURFACE3D surface model (the LiDAR returns of the deck) over the outline, eased at the edges where a road
joins it to the height of the ground there (swissALTI3D), with the side, the slab and the parapets along the edges
over a drop; the roads of the network and of the corridor stay out of the outline.
beamng/dati/ponti.json lists every bridge (swissTLM3D id, place, length, height above the ground,
the check flags) and holds the manual corrections, read back at every build:
  "z0" / "z1": deck height at the first / last end (m), "profile": "straight" (a straight deck
  between the ends) or "tlm" (the 3D line of swissTLM3D, met to the network at the ends: a footbridge
  over a road with its stairs), "type": "open" | "culvert", "skip": true (no deck: the road follows
  the ground), "deck": "survey" (v3.1: the deck on the survey's outline, above). bridge_report.py draws the
  profile and a view of every bridge for the review.
No pier stands on a road or path of the network (the one under the bridge).
"""
import json, os
import numpy as np
import shapely
from scipy.spatial import cKDTree
from config import WORK, ZONE
import network
from italy_mats import ASPHALT_TILE

HERE = os.path.dirname(os.path.abspath(__file__))
PONTI = os.path.join(os.path.dirname(HERE), "dati", "ponti.json")
SLAB = 0.6
PARAPET = 1.0
RAIL = 1.0
PARAPET_W = 0.3
PIER = 25.0
PIER_H = 4.0
PIER_W = 1.2
LOW = 1.5
EXTRA_W = 0.3          # m of deck beyond the carriageway on each side
PARAPET_DROP = 0.6     # m of drop beside the deck edge that needs a parapet
JOIN_NEAR = 0.6        # m beyond the edge of a deck: another deck or a road there, at its height, is one surface with it
LINK_HW = 1.5          # m from a link across a surveyed carriageway to the edge of its deck, at most
JOIN_DZ = 0.6
STUB, STUB_DROP = 5.0, 2.5         # m: a piece of parapet on its own this short, over a drop this small, is a block in the way (no_stubs)
ON_ROAD, ON_DROP, ON_LOW = 40.0, 0.3, 0.25    # m the parapet goes on before a deck, while the road beside is this much lower; its height at the end
GAP = 8.0              # m: no gap this short in a parapet where the drop is still ON_DROP m
PARAPET_RUN = 2.0      # m the parapet goes on beyond it
CORNER, CORNER_BACK = 6.0, 3.0     # m between the ends of two parapets at the corner of two decks; m the floor reaches back (corners)
CORNER_ROAD = 2.2      # m outside it: a road there at this height is no corner to close
SEAM_ANGLE = 20.0      # degrees between two decks that follow one another, at most (one_seam)
TWIN_GAP = 10.0        # m between two road decks side by side that are one bridge
TWIN_DZ = 0.6          # m of height between them, at most (Ticino zones)
OVERLAP_DZ = 0.15      # m: two decks closer in height may overlap, others share the room between their lines
TWIN_ANGLE = 25.0      # degrees between their directions, at most
MEDIAN_KERB = 0.12     # m of the median between them over the decks
SURVEY_ON = 3.0        # m of a line over a survey bridge polygon for the polygon to be its deck
SURVEY_IN = 1.0        # m inside the outline: the surface model cells of the deck plane
SURVEY_RMS = 0.35      # m: a plane further from the cells than this is not a deck (the lines' heights then)
SURVEY_OFF = 1.5       # m: nor a plane further than this from the heights of the lines on it
MOUTH_NEAR, MOUTH_DZ = 2.0, 3.0      # m: a bridge end this near the end of a tunnel (in plan, in height) is at its mouth
SURVEY_JOIN = 0.5      # m: an edge with the ground within this of the deck 1-3 m out is a road joining the deck
SURVEY_FADE = 6.0      # m: how far into the deck the joins pull its height
SURVEY_CELL = 1.0      # m, the triangles of the top
SURVEY_HULL = 1.12     # the hull of a deck's outline if it is at most this much larger
SURVEY_ROAD = 0.5      # m: a road surface this close to the deck just outside its edge is a road joining the deck (one
                       # further off is a path under or beside it: the edge there is no join, also with the ground)
SURVEY_ROAD_OUT = (0.25, 0.5, 1.0)   # m outside the edge where the joining road surface is read (the first found)
_survey = {}


def load_overrides():
    if not os.path.exists(PONTI):
        return {}
    return {b["tlm"]: b for b in json.load(open(PONTI, encoding="utf-8"))["ponti"]}


def half_width(st, s):
    a, n = s["first"], s["n"]
    return 0.5 * float(np.median(st["width"][a:a + n])) + EXTRA_W


_edges = {}
_beside = {}           # line id: (left, right) stations whose edge is the border of a road beside the deck (deck_edges)
EDGE_OUT = 4.5         # m of deck beyond the carriageway at most (sidewalk, hard shoulder, parapet)
EDGE_ROAD = 2.5        # m ... where the survey has no bridge polygon, only the road's own
EDGE_JOIN = 8.0        # m over which a deck goes from the width of the road it meets to its own
EDGE_PROBE = (1.5, 3.0, 5.0)    # m before a deck's end where the road that meets it is measured


def _reach(area, C, D, far, step=0.1):
    """m from the points C along the directions D (n, 2) to the edge of `area` (prepared), NaN where C is not in it or
    the edge is further than `far` (n,)."""
    tt = np.arange(0.0, float(np.max(far)) + step, step)
    X = C[:, None] + D[:, None] * tt[None, :, None]
    ins = shapely.contains_xy(area, X[..., 0].ravel(), X[..., 1].ravel()).reshape(len(C), len(tt))
    gone = ins.all(1)
    r = tt[np.argmin(ins, axis=1)]
    return np.where(ins[:, 0] & ~gone & (r <= far), r, np.nan)


def deck_edges(segs, x, y, nx, ny, w, z):
    """v3.8, Ticino zones: {line id: (left, right)} m from the line to the edges of the deck of every road bridge, per
    station. Up to v3.7 a deck was a strip of one width, that of the carriageway, while the road that meets it is
    meshed on the survey's polygons, sidewalks and hard shoulders included: every bridge was narrower than its road.
    The edges are those of the survey's bridge polygon (SOSF ponte_passerella) around the line, else of its carriageway
    and sidewalks, never within the carriageway nor more than EDGE_OUT m outside it; at an end at least as far out as
    the road that joins there. Two decks side by side on one level meet halfway."""
    if "all" in _edges:
        return _edges["all"]
    import pickle
    from scipy.ndimage import gaussian_filter1d, median_filter
    av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
    todo = [s for s in segs if s["bridge"] and s["kind"] == "road" and s["n"] >= 2]
    out = {}
    if not todo:
        _edges["all"] = out
        return out
    lines = [shapely.LineString(np.column_stack([x[s["first"]:s["first"] + s["n"]], y[s["first"]:s["first"] + s["n"]]]))
             for s in todo]
    tree = shapely.STRtree(lines)

    def near(polys):
        if not polys:
            return shapely.Polygon()
        hit = np.unique(tree.query(polys, predicate="dwithin", distance=25.0)[0])
        g = shapely.union_all([polys[i] for i in hit]).buffer(0.05) if len(hit) else shapely.Polygon()
        shapely.prepare(g)
        return g
    B = near([g for g, _ in av.get("SOSF", {}).get("ponte_passerella", []) if g.area > 1.0])
    R = near([g for c in ("strada_sentiero", "marciapiede", "spartitraffico") for g, _ in av["LCSF"].get(c, [])])
    other = np.concatenate([np.arange(s["first"], s["first"] + s["n"]) for s in todo])
    from scipy.spatial import cKDTree
    kt = cKDTree(np.column_stack([x[other], y[other]]))
    # the roads on the ground that run beside a deck, higher or lower (network.step_beside)
    land = [np.arange(s["first"], s["first"] + s["n"]) for s in segs if not s["bridge"] and s["kind"] == "road" and s["n"] >= 2]
    land = np.concatenate(land) if land else np.zeros(0, int)
    roads = [g for g, _ in av["LCSF"].get("strada_sentiero", [])]
    lx = np.column_stack([x[land], y[land], z[land], -ny[land], nx[land]])
    lt, lp = cKDTree(lx[:, :2]), network.polygon_at(lx[:, :2], roads)
    _edges["roads"] = (lx, lt, lp, roads)
    seg_o = np.concatenate([np.full(s["n"], s["id"]) for s in todo])
    for s in todo:
        a, n = s["first"], s["n"]
        P = np.column_stack([x[a:a + n], y[a:a + n]])
        N = np.column_stack([nx[a:a + n], ny[a:a + n]])
        T = np.column_stack([N[:, 1], -N[:, 0]])
        hw = 0.5 * np.maximum(w[a:a + n], 0.9 * float(np.median(w[a:a + n])))
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        # the free room on each side: halfway to the carriageway of the next deck on this level
        room = np.full((n, 2), np.inf)
        for i, lst in enumerate(kt.query_ball_point(P, 2 * float(hw.max()) + 2 * EDGE_OUT + 8.0)):
            j = other[[k for k in lst if seg_o[k] != s["id"]]] if len(lst) else other[:0]
            if not len(j):
                continue
            d = np.column_stack([x[j], y[j]]) - P[i]
            off, along = d @ N[i], d @ T[i]
            par = np.abs(nx[j] * N[i, 0] + ny[j] * N[i, 1]) > 0.9
            ok = (np.abs(along) < 1.5) & par & (np.abs(z[j] - z[a + i]) < 2.0) & (np.abs(off) > 1.0)
            for side, sg in ((0, 1.0), (1, -1.0)):
                m = ok & (off * sg > 0)
                if m.any():
                    free = off[m] * sg - 0.5 * w[j[m]] - hw[i]
                    # two lanes that part on a bridge: the higher deck lay over half of the lower lane
                    high = np.clip((np.abs(z[j[m]] - z[a + i]) - OVERLAP_DZ) / 0.3, 0.0, 1.0)
                    free = np.maximum(free, -0.8 * hw[i] * high)
                    room[i, side] = float(np.min(free)) / 2
        beside = network.step_beside(P, N, z[a:a + n], network.polygon_at(P, roads), lx, lt, lp, roads, half=0.5 * w[land])
        beside = np.maximum(beside, 0.5 * network.CLASSES[s["class"]][0] if s["class"] in network.CLASSES else 1.5)
        res, at = [], []
        for side, sg in ((0, 1.0), (1, -1.0)):
            far = hw + EDGE_OUT
            r = _reach(B, P, N * sg, far)
            r2 = _reach(R, P, N * sg, hw + EDGE_ROAD)       # further out it is the road that joins or passes beside
            on_b = shapely.contains_xy(B, P[:, 0], P[:, 1])
            r = np.where(on_b, r, r2)
            ok = np.isfinite(r)
            if ok.sum() >= 3:
                i = np.arange(n)
                r = np.interp(i, i[ok], r[ok])
                r = gaussian_filter1d(median_filter(r, min(9, n | 1), mode="nearest"), 1.5, mode="nearest")
            else:
                r = hw + EXTRA_W
            r = np.maximum(r, hw + EXTRA_W)
            for e, dist in ((0, arc), (-1, arc[-1] - arc)):       # the road that meets the deck
                t = -T[e] if e == 0 else T[e]
                C = P[e] + t * np.array(EDGE_PROBE)[:, None]
                q = _reach(R, C, np.repeat((N[e] * sg)[None], len(C), 0), np.full(len(C), hw[e] + EDGE_OUT))
                if np.isfinite(q).any():
                    q = float(np.nanmax(q))
                    r = np.maximum(r, r + (q - r) * np.clip(1.0 - dist / EDGE_JOIN, 0.0, 1.0))
            r = np.minimum(r, hw + room[:, side])
            at.append(beside[:, side] <= r)
            res.append(np.minimum(r, beside[:, side]))
        _beside[s["id"]] = tuple(at)
        if s["class"] == "Verbindung" and s["length"] <= network.LINK_MAX and not on_b.any() and \
                shapely.contains_xy(R, P[:, 0], P[:, 1]).any():
            # a link across a surveyed carriageway: the road round it has the slope of the lanes, a wide level deck
            # stood 0.5 m over it (Monte Ceneri, 2026-12-25)
            res = [np.minimum(e, LINK_HW) for e in res]
        out[s["id"]] = (res[0], res[1])
    _edges["all"] = out
    d = np.concatenate([a + b for a, b in out.values()]) - np.concatenate(
        [w[s["first"]:s["first"] + s["n"]] for s in todo])
    print("bridge decks on the edges of the survey: %d, wider than their carriageway by %.1f m (p50), %.1f m (p95)"
          % (len(out), np.percentile(d, 50), np.percentile(d, 95)), flush=True)
    return out


def deck_foot(P, N, left, right, more=0.0):
    """The footprint of a deck with its edges left and right of the line, `more` m wider on each side (or (left, right))."""
    more = more if isinstance(more, tuple) else (more, more)
    A, B = P + N * (np.asarray(left) + more[0])[:, None], P - N * (np.asarray(right) + more[1])[:, None]
    quads = shapely.polygons(np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1))
    return shapely.union_all(shapely.make_valid(quads)).buffer(0.01, join_style="mitre")


def survey_decks(segs=None, x=None, y=None, w=None):
    """v3.1: the decks on the survey's outline, [(footprint, [line ids])], of the bridges marked "deck": "survey" in
    ponti.json: the survey bridge polygons each line runs over for SURVEY_ON m or more and the polygons beside them,
    the lines whose polygons touch one deck; with the strip of each line where it goes on past the polygons (onto
    the abutment, where the terrain model slopes down under the bridge's end). Computed once per build (the
    network and the corridor cut them out before the bridges are built)."""
    if "decks" in _survey:
        return _survey["decks"]
    if segs is None:
        segs, st, _ = network.load()
        x, y, w = st["x"], st["y"], st["width"]
    over = load_overrides()
    want = [s for s in segs if s["bridge"] and over.get(s["tlm"], {}).get("deck") == "survey"]
    groups = []
    if want:
        import pickle
        av = pickle.load(open(os.path.join(WORK, "av_local.pkl"), "rb"))
        polys = [g for g, _ in av["SOSF"].get("ponte_passerella", []) if g.area > 1.0]
        tree = shapely.STRtree(polys)
        for s in want:
            a, n = s["first"], s["n"]
            L = shapely.LineString(np.column_stack([x[a:a + n], y[a:a + n]]))
            took = {int(i) for i in tree.query(L) if polys[i].intersection(L).length >= SURVEY_ON}
            while took:                                # and the polygons beside them (a bridge drawn in parts)
                more = {int(i) for i in tree.query(shapely.union_all([polys[k] for k in took]).buffer(0.2),
                                                   predicate="intersects")} - took
                if not more:
                    break
                took |= more
            took = [polys[i] for i in sorted(took)]
            if not took:
                print("survey deck: no survey bridge under %s, a strip deck" % s["tlm"], flush=True)
                continue
            strip = L.buffer(half_width({"width": w}, s), cap_style="flat")
            groups.append([shapely.union_all(took + [strip]), {s["id"]}])
        merged = True
        while merged:                                  # the lines over one bridge: one deck
            merged = False
            for i in range(len(groups)):
                for j in range(i + 1, len(groups)):
                    if groups[i][0].buffer(0.2).intersects(groups[j][0]):
                        groups[i] = [shapely.union_all([groups[i][0], groups[j][0]]), groups[i][1] | groups[j][1]]
                        del groups[j]
                        merged = True
                        break
                if merged:
                    break
    from shapely.geometry.polygon import orient
    out = []
    for g, ids in groups:
        # the survey polygons of one bridge side by side, the strips past them: no sliver or notch between them (the
        # hull where it adds little: the corners between a strip and the polygon's edge are road)
        g = g.buffer(0.05, join_style="mitre").buffer(-0.05, join_style="mitre")
        g = max(shapely.get_parts(g), key=lambda p: p.area)
        if g.convex_hull.area <= SURVEY_HULL * g.area:
            g = g.convex_hull
        out.append((orient(g), sorted(ids)))
    _survey["decks"] = out
    return out


def survey_height(foot, ground, P_line, z_line, dsm=None, surface=None):
    """Height (x, y) -> z of the top of a survey deck: the plane of the surface model (swissSURFACE3D, the deck's
    LiDAR returns) over the outline SURVEY_IN m inside it, fitted without the cells off it (vehicles, a lamp post);
    the heights of the lines on it where there is no such plane. Where a road joins the deck the height goes to the
    road's over SURVEY_FADE m: v3.1, the road surface just outside the edge (surface(x, y, z near): the meshes of the
    corridor and of the network, NaN where there is none) within SURVEY_ROAD m of the deck; elsewhere the ground 1-3 m
    out within SURVEY_JOIN m of it. Returns (fn, info)."""
    from scipy.spatial import cKDTree
    info = {}
    base = None
    if dsm is None and any(os.path.exists(os.path.join(WORK, f)) for f in ("dsm05.npz", "dsm05.npy")):
        from geo import Grid                           # a big grid is stored as dsm05.npy + .json (Grid.save)
        dsm = Grid.load(os.path.join(WORK, "dsm05.npz"))
    if dsm is not None:
        x0, y0, x1, y1 = foot.bounds
        win, _, _ = dsm.window(x0, y0, x1, y1, pad=2)
        h, w = win.a.shape
        cx = win.x_min + (np.arange(w) + 0.5) * win.res
        cy = win.y_max - (np.arange(h) + 0.5) * win.res
        X, Y = np.meshgrid(cx, cy)
        inner = foot.buffer(-SURVEY_IN)
        m = shapely.contains_xy(inner, X, Y) & np.isfinite(win.a)
        if m.sum() >= 12:
            c = np.array(foot.centroid.coords[0])
            A = np.column_stack([X[m] - c[0], Y[m] - c[1], np.ones(m.sum())])
            Z = np.asarray(win.a, np.float64)[m]
            keep = np.ones(len(Z), bool)
            for _ in range(4):
                co = np.linalg.lstsq(A[keep], Z[keep], rcond=None)[0]
                r = Z - A @ co
                mad = 1.4826 * np.median(np.abs(r[keep] - np.median(r[keep])))
                keep = np.abs(r) <= max(3.0 * mad, 0.15)
            rms = float(np.sqrt(np.mean(r[keep] ** 2)))
            zl = float(np.median(z_line - (co[2] + (P_line - c) @ co[:2])))
            info.update(plane_rms=round(rms, 3), plane_vs_lines=round(zl, 2), cells=int(keep.sum()),
                        cross_grade=round(float(np.hypot(*co[:2])), 3))
            if rms <= SURVEY_RMS and abs(zl) <= SURVEY_OFF:
                base = lambda x, y, co=co, c=c: co[2] + (np.asarray(x) - c[0]) * co[0] + (np.asarray(y) - c[1]) * co[1]
    if base is None:                                   # the lines' heights, as the deck between twin decks
        kt = cKDTree(P_line)

        def base(x, y):
            q = np.column_stack([np.ravel(x), np.ravel(y)])
            d, k = kt.query(q, k=min(4, len(P_line)))
            d, k = d.reshape(len(q), -1), k.reshape(len(q), -1)
            wt = 1.0 / np.maximum(d, 0.1)
            return ((z_line[k] * wt).sum(1) / wt.sum(1)).reshape(np.shape(x))
        info["plane"] = "none: the heights of the lines"
    # the joins along the outline
    ring = foot.exterior
    s = np.arange(0.0, ring.length, 1.0)
    E = np.array([ring.interpolate(v).coords[0] for v in s])
    E2 = np.array([ring.interpolate(v + 0.05).coords[0] for v in s])
    T = E2 - E
    T /= np.maximum(np.linalg.norm(T, axis=1)[:, None], 1e-9)
    Nout = np.column_stack([T[:, 1], -T[:, 0]])          # exterior counter-clockwise: right of the way is out
    # the ground 1 to 3 m out, the highest (the terrain model slopes down for a metre or two at a bridge's end)
    g = np.max([np.asarray(ground((E + Nout * k)[:, 0], (E + Nout * k)[:, 1]), np.float64) for k in (1.0, 2.0, 3.0)], 0)
    zb = base(E[:, 0], E[:, 1])
    d = g - zb
    join = np.abs(d) <= SURVEY_JOIN
    # v3.1: where a road surface (the corridor's, the network's) meets the edge, the deck goes to its height there:
    # pulled to the bare ground the deck stood up to 0.45 m over or under the road that joins it (a step at the
    # Magliaso bridge over the Magliasina, at its corners)
    on_road = np.zeros(len(E), bool)
    if surface is not None:
        zr = np.full(len(E), np.nan)
        other = np.zeros(len(E), bool)
        for k in SURVEY_ROAD_OUT:
            Q = E + Nout * k
            h = np.asarray(surface(Q[:, 0], Q[:, 1], zb), np.float64)
            new = ~np.isfinite(zr) & np.isfinite(h) & (np.abs(h - zb) <= SURVEY_ROAD)
            zr[new] = h[new]
            other |= np.isfinite(h)
        on_road = np.isfinite(zr)
        d = np.where(on_road, zr - zb, d)
        join = on_road | (join & ~other)                # a road surface off the deck's height: a drop, no join
        info["road_joins_m"] = int(on_road.sum())
    info["joins_m"] = int(join.sum())
    info["join_step_max"] = round(float(np.abs(d[join]).max()), 2) if join.any() else 0.0
    Ej, dj = E[join], d[join]
    tj = cKDTree(Ej) if len(Ej) else None

    def fn(x, y):
        z = base(x, y)
        if tj is None:
            return z
        q = np.column_stack([np.ravel(x), np.ravel(y)])
        dd, k = tj.query(q, k=min(8, len(Ej)))
        dd, k = dd.reshape(len(q), -1), k.reshape(len(q), -1)
        # v3.1: the edge itself on the joins' heights (a floor of 0.5 m left it at a mean of the joins 1-2 m around)
        wt = 1.0 / np.maximum(dd, 0.05) ** 2
        corr = (dj[k] * wt).sum(1) / (wt.sum(1) + 1.0 / SURVEY_FADE ** 2)
        return z + corr.reshape(np.shape(z))
    fn.edge = (E, Nout, join)
    return fn, info


def survey_geometry(foot, zfn, ground, kind):
    """Triangles (k, 3, 3) of a survey deck: (top, sides and underside, parapets), facing outwards. The parapets
    stand on the edges over a drop of PARAPET_DROP m (not where a road joins), PARAPET_W m wide inside the edge."""
    import road_mesh
    V, T = road_mesh.mesh_polygon(foot, zfn, cell=SURVEY_CELL)
    top = V[T]
    n = np.cross(top[:, 1] - top[:, 0], top[:, 2] - top[:, 0])
    top[n[:, 2] < 0] = top[n[:, 2] < 0][:, ::-1]
    under = top[:, ::-1].copy()
    under[:, :, 2] -= SLAB
    sides, par = [under], []
    up = np.array([0, 0, 1.0])
    ph = PARAPET if kind == "road" else RAIL
    rise = np.array([0, 0, ph])
    for ring in [foot.exterior] + list(foot.interiors):
        # points every <= 1 m along the ring, the outward normal of every piece (orient(): the outline runs
        # counter-clockwise, the holes clockwise, so the outside of the deck is on the right of both)
        P = np.array(shapely.segmentize(shapely.LineString(np.array(ring.coords)), 1.0).coords)
        z = zfn(P[:, 0], P[:, 1])
        D = np.diff(P, axis=0)
        Lg = np.maximum(np.linalg.norm(D, axis=1), 1e-9)
        Tn = D / Lg[:, None]
        Nn = np.column_stack([Tn[:, 1], -Tn[:, 0]])
        for i in range(len(D)):
            sides.append(_quad(np.r_[P[i], z[i]], np.r_[P[i + 1], z[i + 1]], np.r_[P[i + 1], z[i + 1] - SLAB],
                               np.r_[P[i], z[i] - SLAB], np.r_[Nn[i], 0.0]))
        M = 0.5 * (P[:-1] + P[1:])
        g = np.max([np.asarray(ground((M + Nn * k)[:, 0], (M + Nn * k)[:, 1]), np.float64) for k in (1.0, 2.0, 3.0)], 0)
        drop = (0.5 * (z[:-1] + z[1:]) - g) > PARAPET_DROP
        drop &= Lg > 1e-6
        # runs of pieces over a drop (a ring is closed: a run may go on past its start)
        idx = np.flatnonzero(np.diff(np.r_[0, drop.astype(int), 0]))
        runs = list(zip(idx[0::2], idx[1::2]))
        if len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == len(drop):
            runs = [(runs[-1][0], runs[0][1] + len(drop))] + runs[1:-1]
        for a, b in runs:
            seq = [i % len(drop) for i in range(a, b)]
            if sum(Lg[i] for i in seq) < 1.5:
                continue
            for i in seq:
                o0, o1 = np.r_[P[i], z[i]], np.r_[P[i + 1], z[i + 1]]
                i0 = np.r_[P[i] - Nn[i] * PARAPET_W, z[i]]
                i1 = np.r_[P[i + 1] - Nn[i] * PARAPET_W, z[i + 1]]
                par.append(_quad(o0, o1, o1 + rise, o0 + rise, np.r_[Nn[i], 0.0]))
                par.append(_quad(i0, i1, i1 + rise, i0 + rise, np.r_[-Nn[i], 0.0]))
                par.append(_quad(o0 + rise, o1 + rise, i1 + rise, i0 + rise, up))
            for i, k, s_ in ((seq[0], seq[0], -1.0), (seq[-1], seq[-1] + 1, 1.0)):
                o = np.r_[P[k], z[k]]
                ii = np.r_[P[k] - Nn[i] * PARAPET_W, z[k]]
                par.append(_quad(o, ii, ii + rise, o + rise, np.r_[Tn[i] * s_, 0.0]))
    cat = lambda L_: np.concatenate(L_) if L_ else np.zeros((0, 3, 3))
    return top, cat(sides), cat(par)


def _quad(a, b, c, d, out):
    """Two triangles of the quad a-b-c-d facing `out`."""
    t = np.array([a, b, c, a, c, d], np.float64).reshape(2, 3, 3)
    nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flip = (nrm @ np.asarray(out, np.float64)) < 0
    t[flip] = t[flip][:, ::-1]
    return t


def parapet_runs(z, ground, s, without=None):
    """[(first, last + 1)] of the stations of one edge of a deck that get a parapet: z the deck, ground the ground under the
    edge, s m along it, without: the stations joined to another deck or a road."""
    # v3.0: the parapet where there is a drop beside the deck (PARAPET_DROP m), carried PARAPET_RUN m on: where
    # the deck lies on the ground at its ends, the approach road goes on wider than the deck, and a parapet
    # there stood as a block on the road
    need = (z - ground) > PARAPET_DROP
    if need.any():
        need = np.abs(s[:, None] - s[np.flatnonzero(need)][None, :]).min(1) <= PARAPET_RUN
    if ZONE and need.any():                            # a drop of 0.55 m between two of 0.8 left 4 m open (Paradiso)
        i = np.flatnonzero(need)
        for p, q in zip(i[:-1], i[1:]):
            if q - p > 1 and s[q] - s[p] <= GAP and ((z - ground)[p + 1:q] > ON_DROP).all():
                need[p:q] = True
    if without is not None:                            # v3.0: the side joined to a twin deck
        need = need & ~without
    e = np.flatnonzero(np.diff(np.r_[0, need.astype(int), 0]))
    return [(a, b) for a, b in zip(e[::2], e[1::2]) if b - a >= 2]


def one_seam(decks):
    """Two road decks that follow one another end on one line across the road: with a normal each, 1 degree apart, a slit 0.25 m
    wide opened at the edge of a deck 24 m wide (Chiasso Centro, ti_2_m3 13101, -16763, 2026-12-28). decks: [(P, N, line)];
    N is changed in place at the ends."""
    ends = [(k, e) for k, (P, _, s) in enumerate(decks) if s["kind"] == "road" and len(P) > 1 for e in (0, -1)]
    if len(ends) < 2:
        return 0
    X = np.array([decks[k][0][e] for k, e in ends])
    pairs = []
    for q, r in cKDTree(X).query_pairs(0.05):
        (k, e), (j, f) = ends[q], ends[r]
        c = float(decks[k][1][e] @ decks[j][1][f])
        # one goes on where the other ends: the same normal at a last and a first station, the opposite one at two of a kind
        if k != j and (e != f) == (c > 0) and abs(c) >= np.cos(np.radians(SEAM_ANGLE)):
            pairs.append((-abs(c), q, r))
    used = set()
    for _, q, r in sorted(pairs):                            # a link across the road may end there too: the straightest pair first
        if q in used or r in used:
            continue
        used |= {q, r}
        (k, e), (j, f) = ends[q], ends[r]
        sg = 1.0 if e != f else -1.0
        m = decks[k][1][e] + sg * decks[j][1][f]
        m = m / np.linalg.norm(m)
        decks[k][1][e], decks[j][1][f] = m, sg * m
    return len(used) // 2


def corners(todo, ground, net=None):
    """Where the parapet of one deck ends and that of the next begins a few metres on, at the corner between them (the first
    stations of a lane that leaves a wider deck lie on it and count as joined): [(top, sides, parapet)] that close the corner.
    At Chiasso Centro (ti_2_m3 13101, -16770) 4 m of the edge stood open over the road below (2026-12-28)."""
    ends = []
    for i, b in enumerate(todo):
        if b["s"]["kind"] != "road" or b.get("survey") is not None or b.get("top") is None:
            continue
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(b["P"], axis=0), axis=1))]
        no = _either(b.get("no_parapet"), b.get("joins"))
        for side, sign in ((0, 1.0), (1, -1.0)):
            E = b["P"] + b["N"] * _side(b, sign) * sign
            for a, c in parapet_runs(b["z"], _low(b.get("beside"), side, ground(E[:, 0], E[:, 1])), s, None if no is None else no[side]):
                for q, on in ((a, a > 0 and no is not None and no[side][a - 1]), (c - 1, c < len(E) and no is not None and no[side][c])):
                    ends.append((i, np.r_[E[q], b["z"][q]], bool(on), side))
    out, used = [], set()
    if len(ends) < 2:
        return out
    P = np.array([e[1] for e in ends])
    feet = [b["foot"] for b in todo if b["s"]["kind"] == "road"]
    for d, i, j in sorted((float(np.hypot(*(P[i] - P[j])[:2])), i, j) for i, j in cKDTree(P[:, :2]).query_pairs(CORNER)):
        if i in used or j in used or ends[i][0] == ends[j][0] or ends[i][3] != ends[j][3] or d < 0.5 or \
                not (ends[i][2] or ends[j][2]) or abs(P[i, 2] - P[j, 2]) > JOIN_DZ:
            continue
        near = shapely.union_all([f for f in feet if f.distance(shapely.Point(P[i, :2])) < CORNER])
        m = 0.5 * (P[i] + P[j])
        t = (P[j] - P[i])[:2] / d
        n = np.array([t[1], -t[0]])
        free = [not shapely.intersects_xy(near, *(m[:2] + n * k * 1.0)) for k in (1.0, -1.0)]
        if free[0] == free[1]:
            continue
        n = n if free[0] else -n
        o = m[:2] + n * 0.8
        if m[2] - float(ground([o[0]], [o[1]])[0]) < PARAPET_DROP or not shapely.intersects_xy(near.buffer(1.0), *m[:2]):
            continue
        if net is not None and getattr(net, "ptree", None) is not None and hasattr(net, "heights"):    # a road goes on there,
            o = m[:2] + n * CORNER_ROAD                # not only a sliver of the survey's polygon outside the decks
            k = [int(q) for q in net.ptree.query(shapely.Point(o), predicate="intersects") if net.polys[int(q)]["cls"] in ("road", "strip_road")]
            if len(k) and (np.abs(net.heights(np.full(len(k), o[0]), np.full(len(k), o[1]), np.array(k)) - m[2]) < JOIN_DZ).any():
                continue
        # the floor from the line of the parapet back to the decks
        back = shapely.Polygon([P[i, :2], P[j, :2], P[j, :2] - n * CORNER_BACK, P[i, :2] - n * CORNER_BACK]).difference(near.buffer(-0.02))
        top, sides, h = [], [], lambda q: P[i, 2] + (P[j, 2] - P[i, 2]) * np.clip((q[:, :2] - P[i, :2]) @ t / d, 0, 1)
        for g in getattr(back, "geoms", [back]):
            if g.geom_type != "Polygon" or g.area < 0.02 or g.distance(shapely.LineString([P[i, :2], P[j, :2]])) > 0.05:
                continue
            for tr in shapely.constrained_delaunay_triangles(g).geoms:
                q = np.array(tr.exterior.coords[:3])
                q = np.column_stack([q, h(q)])
                q = q if np.cross(q[1] - q[0], q[2] - q[0])[2] > 0 else q[::-1]
                top.append(q[None]), sides.append((q - [0, 0, SLAB])[None, ::-1])
        up, rise, low, ins = np.array([0, 0, 1.0]), np.array([0, 0, PARAPET]), np.array([0, 0, SLAB]), np.r_[n * PARAPET_W, 0.0]
        a, b = P[i], P[j]
        sides.append(_quad(a, b, b - low, a - low, np.r_[n, 0.0]))
        par = [_quad(a, b, b + rise, a + rise, np.r_[n, 0.0]), _quad(a - ins, b - ins, b - ins + rise, a - ins + rise, np.r_[-n, 0.0]),
               _quad(a + rise, b + rise, b - ins + rise, a - ins + rise, up)]
        out.append((np.concatenate(top) if top else np.zeros((0, 3, 3)), np.concatenate(sides), np.concatenate(par)))
        used |= {i, j}
    return out


def deck_geometry(P, N, z, hw, ground, kind, typ, avoid=None, no_parapet=None, beside=None):
    """Triangles (k, 3, 3) of a deck along stations P (n, 2) with normals N and deck heights z:
    (top, sides and underside, parapets, piers), each facing outwards. avoid: the drivable surfaces
    under the bridge (no pier on them). hw: half the width, or (left, right) per station. no_parapet: (left, right) masks of the stations where that side
    of the deck joins a twin deck (no parapet there). beside: (left, right) heights of the road just outside the edge (_low)."""
    n = len(P)
    hl, hr = hw if isinstance(hw, tuple) else (np.full(n, hw), np.full(n, hw))      # v3.8: an edge per station
    L = P + N * hl[:, None]
    R = P - N * hr[:, None]
    up, down = np.array([0, 0, 1.0]), np.array([0, 0, -1.0])
    top = [_quad(np.r_[L[i], z[i]], np.r_[R[i], z[i]], np.r_[R[i + 1], z[i + 1]], np.r_[L[i + 1], z[i + 1]], up)
           for i in range(n - 1)]
    gL, gR = ground(L[:, 0], L[:, 1]), ground(R[:, 0], R[:, 1])
    if typ == "culvert":                               # sides down to the ground
        botL, botR = np.minimum(gL, z - SLAB), np.minimum(gR, z - SLAB)
    else:
        botL, botR = z - SLAB, z - SLAB
    sides = []
    for E, bot, sign in ((L, botL, 1.0), (R, botR, -1.0)):
        for i in range(n - 1):
            out = np.r_[N[i] * sign, 0.0]
            sides.append(_quad(np.r_[E[i], z[i]], np.r_[E[i + 1], z[i + 1]], np.r_[E[i + 1], bot[i + 1]],
                               np.r_[E[i], bot[i]], out))
    for i in range(n - 1):
        sides.append(_quad(np.r_[L[i], botL[i]], np.r_[R[i], botR[i]], np.r_[R[i + 1], botR[i + 1]],
                           np.r_[L[i + 1], botL[i + 1]], down))
    ph = PARAPET if kind == "road" else RAIL
    rise = np.array([0, 0, ph])
    par = []
    T = np.column_stack([N[:, 1], -N[:, 0]])
    sst = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    for E, sign, gE in ((L, 1.0, _low(beside, 0, gL)), (R, -1.0, _low(beside, 1, gR))):
        inner = E - N * sign * PARAPET_W
        for a, b in parapet_runs(z, gE, sst, None if no_parapet is None else no_parapet[0 if sign > 0 else 1]):
            for i in range(a, b - 1):
                o0, o1 = np.r_[E[i], z[i]], np.r_[E[i + 1], z[i + 1]]
                i0, i1 = np.r_[inner[i], z[i]], np.r_[inner[i + 1], z[i + 1]]
                par.append(_quad(o0, o1, o1 + rise, o0 + rise, np.r_[N[i] * sign, 0.0]))
                par.append(_quad(i0, i1, i1 + rise, i0 + rise, np.r_[-N[i] * sign, 0.0]))
                par.append(_quad(o0 + rise, o1 + rise, i1 + rise, i0 + rise, up))
            for i, s_ in ((a, -1.0), (b - 1, 1.0)):
                o, ii = np.r_[E[i], z[i]], np.r_[inner[i], z[i]]
                par.append(_quad(o, ii, ii + rise, o + rise, np.r_[T[i] * s_, 0.0]))
    piers = []
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if typ != "culvert" and s[-1] > PIER:
        k = int(s[-1] // PIER)
        for j in range(1, k + 1):
            sj = s[-1] * j / (k + 1)
            i = int(np.clip(np.searchsorted(s, sj), 1, n - 1))
            f = (sj - s[i - 1]) / max(s[i] - s[i - 1], 1e-9)
            c = P[i - 1] + (P[i] - P[i - 1]) * f
            zc = z[i - 1] + (z[i] - z[i - 1]) * f - SLAB
            g = float(ground([c[0]], [c[1]])[0])
            if zc - g < PIER_H:
                continue
            Nn, Tt = N[i], T[i]
            c = c + Nn * 0.5 * (hl[i] - hr[i])
            hw_p, ht = 0.4 * (hl[i] + hr[i]), PIER_W / 2
            if avoid is not None and avoid.distance(shapely.Point(c)) < hw_p + ht + 0.3:
                continue
            cs = [c + Nn * hw_p + Tt * ht, c - Nn * hw_p + Tt * ht, c - Nn * hw_p - Tt * ht, c + Nn * hw_p - Tt * ht]
            for q in range(4):
                a_, b_ = cs[q], cs[(q + 1) % 4]
                mid = 0.5 * (a_ + b_) - c
                piers.append(_quad(np.r_[a_, g - 0.5], np.r_[b_, g - 0.5], np.r_[b_, zc], np.r_[a_, zc], np.r_[mid, 0.0]))
    cat = lambda L_: np.concatenate(L_) if L_ else np.zeros((0, 3, 3))
    return cat(top), cat(sides), cat(par), cat(piers)


def tunnel_mouths():
    """The ends of the tunnels and galleries, (n, 3) level coordinates: the network has no line there, the road goes on."""
    import tunnels
    E = [Q[i] for kind, _, Q in tunnels.lines() if kind == "road" and len(Q) > 1 for i in (0, -1)]
    return np.array(E, np.float64).reshape(-1, 3)


def _mouth(mouths, p, z):
    """The height of the tunnel that goes on where a deck ends (p, z), None without one."""
    if mouths is None or not len(mouths):
        return None
    d = np.hypot(mouths[:, 0] - p[0], mouths[:, 1] - p[1]) + 1e9 * (np.abs(mouths[:, 2] - z) >= MOUTH_DZ)
    return float(mouths[d.argmin(), 2]) if d.min() < MOUTH_NEAR else None


def _tilted(P, z, end, to):
    """The heights z along P with their end 0 or 1 at the height `to`, the other end as it is."""
    ss = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    w = ss / max(ss[-1], 1e-9) if end == 1 else 1.0 - ss / max(ss[-1], 1e-9)
    return z + (to - z[0 if end == 0 else -1]) * w


def ends_to_ground(P, N, z, s, degree, ground, max_ext=60.0, mouths=None):
    """A bridge end where the network ends (the area cuts the line; a footbridge on its own):
    a deck end in the air carries on straight until the ground comes within 1 m of it, at most
    max_ext m, easing down onto it; a deck end below the ground rises to it (the deck is tilted
    towards that end). An end at the mouth of a tunnel (`mouths`, tunnel_mouths) is no end: it goes to the tunnel's height, the
    ground there is the hill over the portal (Mergoscia, ti_0_3 -3067, 23918: the deck rose 2.4 m in front of the tube).
    Returns P, N, z and the notes of what was done."""
    notes = []
    for end in (0, 1):
        if degree.get(s["nodes"][end], 0) != 1 or len(P) < 2:
            continue
        i, j = (0, 1) if end == 0 else (len(P) - 1, len(P) - 2)
        at = _mouth(mouths, P[i], z[i])
        if at is not None:
            z = _tilted(P, z, end, at)
            notes.append("at a tunnel")
            continue
        g = float(ground([P[i][0]], [P[i][1]])[0])
        if z[i] - g > 1.5:
            u = (P[i] - P[j]) / max(np.linalg.norm(P[i] - P[j]), 1e-9)
            add, reached, gq = [], False, g
            for k in np.arange(2.0, max_ext + 0.1, 2.0):
                q = P[i] + u * k
                add.append(q)
                gq = float(ground([q[0]], [q[1]])[0])
                if gq >= z[i] - 1.0:
                    reached = True
                    break
            if not reached:
                notes.append("suspended")
                continue
            A = np.array(add)
            ze = np.linspace(z[i], min(z[i], gq + 0.05), len(A) + 1)[1:]    # easing onto the ground
            if end == 0:
                P = np.vstack([A[::-1], P]); N = np.vstack([np.repeat(N[:1], len(A), 0), N])
                z = np.r_[ze[::-1], z]
            else:
                P = np.vstack([P, A]); N = np.vstack([N, np.repeat(N[-1:], len(A), 0)])
                z = np.r_[z, ze]
            notes.append("extended %d m" % round(2.0 * len(A)))
        elif z[i] - g < -0.5:
            z = _tilted(P, z, end, g)
            notes.append("joined to terrain")
    return P, N, z, notes


def _keep_heights(z):
    """The heights of the decks into work/network_surface.npz too: a build that goes on after the roads reads them there."""
    f = os.path.join(WORK, "network_surface.npz")
    if not os.path.exists(f):
        return
    old = dict(np.load(f))
    if len(old["z"]) == len(z):
        with open(f + ".part", "wb") as h:
            np.savez_compressed(h, **{**old, "z": z})
        os.replace(f + ".part", f)


def build(net, ground, on_mesh, on_carve_min, xs, ys, exclude=None, surface=None):
    """Deck meshes of every bridge (on_mesh(x, y, material, uv tile, soup, kind)), the ground
    under them lowered where it rises above the slab (on_carve_min(rows, cols, z)), the record of
    every bridge in ponti.json. `exclude`: polygon of the cantonale corridor (its bridges stay).
    `surface(x, y, z)`: the height of the road meshes already built nearest to z (NaN: none), v3.1."""
    import shapely
    from rasterio import features
    from rasterio.transform import Affine
    segs = net.segs
    st_x, st_y = net.x, net.y
    over = load_overrides()
    records = []
    sq = xs[1] - xs[0]
    degree = {}
    for q in segs:
        for nd in q["nodes"]:
            degree[nd] = degree.get(nd, 0) + 1
    sdecks = survey_decks(segs, st_x, st_y, net.w)   # v3.1: decks on the survey's outline
    on_survey = {i: k for k, (_, ids) in enumerate(sdecks) for i in ids}
    edges = deck_edges(segs, st_x, st_y, net.nx, net.ny, net.w, net.z) if ZONE else {}

    def carve(foot, zf):
        """The ground under a deck no higher than the underside of its slab (zf: its top)."""
        x0, y0, x1, y1 = foot.bounds
        c0, c1 = max(int(np.searchsorted(xs, x0)) - 1, 0), min(int(np.searchsorted(xs, x1)) + 1, len(xs))
        r0, r1 = max(int(np.searchsorted(ys, y0)) - 1, 0), min(int(np.searchsorted(ys, y1)) + 1, len(ys))
        if c1 > c0 and r1 > r0:
            tr = Affine(sq, 0, xs[c0] - 0.5 * sq, 0, sq, ys[r0] - 0.5 * sq)
            m = features.rasterize([(foot, 1)], out_shape=(r1 - r0, c1 - c0), transform=tr, fill=0, dtype=np.uint8,
                                   all_touched=True).astype(bool)
            rr, cc = np.nonzero(m)
            if len(rr):
                on_carve_min(r0 + rr, c0 + cc, zf(xs[c0 + cc], ys[r0 + rr]) - SLAB - 0.15)
    mouths = tunnel_mouths() if ZONE else None
    todo, moved = [], False
    for s in segs:
        if not s["bridge"]:
            continue
        a, n = s["first"], s["n"]
        P = np.column_stack([st_x[a:a + n], st_y[a:a + n]])
        if exclude is not None and s["id"] not in on_survey and shapely.LineString(P).within(exclude.buffer(1.0)):
            continue
        N = np.column_stack([net.nx[a:a + n], net.ny[a:a + n]])
        z = net.z[a:a + n].copy()
        o = over.get(s["tlm"], {})
        if o.get("skip"):
            continue
        if o.get("profile") == "straight" or "z0" in o or "z1" in o:
            z0 = float(o.get("z0", z[0])); z1 = float(o.get("z1", z[-1]))
            ss = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
            z = z0 + (z1 - z0) * ss / max(ss[-1], 1e-9)
        hw = half_width({"width": net.w}, s)
        z_line = z.copy()                              # on the stations (checks)
        notes = []
        if not ("z0" in o or "z1" in o or o.get("profile")):
            P, N, z, notes = ends_to_ground(P, N, z, s, degree, ground, mouths=mouths)
        if ZONE:                                       # the AI road and the paint run on net.z: 2 m under a deck whose end was
            k = cKDTree(P).query(np.column_stack([st_x[a:a + n], st_y[a:a + n]]))[1]       # raised to a gallery's floor
            moved = moved or float(np.abs(z[k] - z_line).max()) > 0.01
            net.z[a:a + n] = z_line = z[k]
        lr = None
        if s["id"] in edges and s["id"] not in on_survey:
            k = cKDTree(np.column_stack([st_x[a:a + n], st_y[a:a + n]])).query(P)[1]       # P may go on past the line
            lr = tuple(e[k] for e in edges[s["id"]])
        todo.append(dict(s=s, a=a, n=n, P=P, N=N, z=z, o=o, hw=hw, z_line=z_line, notes=notes, lr=lr, survey=on_survey.get(s["id"])))
    if ZONE:
        print("bridges: decks that end on one line:", one_seam([(b["P"], b["N"], b["s"]) for b in todo if b["lr"] is not None]), flush=True)
    for b in todo:
        b["foot"] = shapely.LineString(b["P"]).buffer(b["hw"], cap_style="flat") if b["lr"] is None else deck_foot(b["P"], b["N"], *b["lr"])
    if moved:
        _keep_heights(net.z)
    plain = [i for i, b in enumerate(todo) if b["survey"] is None]      # the survey decks have no twins
    twins = [(plain[i], plain[j]) for i, j in twin_pairs([todo[i] for i in plain])]
    if ZONE:
        no_parapet_at_joins([todo[i] for i in plain], net, ground)
        print("bridges: pieces of parapet on their own left out:", no_stubs([todo[i] for i in plain], ground), flush=True)
    for b in todo:
        s, a, n, P, N, z, o, hw, z_line, notes = (b[k] for k in ("s", "a", "n", "P", "N", "z", "o", "hw", "z_line", "notes"))
        g = ground(P[:, 0], P[:, 1])
        clear = z - SLAB - g
        typ = o.get("type") or ("culvert" if clear.max() < LOW else "open")
        avoid = None
        if getattr(net, "ptree", None) is not None:
            under = net.ptree.query(b["foot"].buffer(3.0), predicate="intersects")
            if len(under):
                avoid = shapely.union_all([net.polys[i]["geom"] for i in under])
        if ZONE:                                        # v3.8: nor on the deck of a bridge that passes below
            low = [t["foot"] for t in todo if t is not b and t["foot"].intersects(b["foot"]) and _below(t, b)]
            if low:
                avoid = shapely.union_all(low + ([avoid] if avoid is not None else []))
        mat_top = {("road", "hard"): "mp_road_asphalt", ("road", "natural"): "mp_road_gravel",
                   ("path", "hard"): "mp_path_paved", ("path", "natural"): "mp_path_dirt"}[(s["kind"], s["surface"])]
        b["mat_top"] = mat_top
        cxy = P.mean(0)
        if twins:
            notes = notes + [f"twin of {t}" for t in b.get("twin_of", [])]
        if b["survey"] is not None:                    # built below, one deck for all its lines
            notes = notes + ["survey deck"]
            top = None
        elif ZONE and s["length"] <= network.LINK_MAX and _laid(b, todo):      # a link between two lanes (network.deck_links)
            notes = notes + ["on the decks it joins"]
            top = None
        else:
            top, sides, par, piers = deck_geometry(P, N, z, b["lr"] or hw, ground, s["kind"], typ, avoid,
                                                _either(b.get("no_parapet"), b.get("joins")), b.get("beside"))
        b["top"] = top
        if top is not None:
            on_mesh(cxy[0], cxy[1], mat_top, ASPHALT_TILE if mat_top in ("mp_road_asphalt", "mp_path_paved", "mp_sidewalk", "mp_hard_asphalt") else 1.25, top, "top")
            on_mesh(cxy[0], cxy[1], "mp_road_wall", 1.6, sides, "side")
            if len(par):
                on_mesh(cxy[0], cxy[1], "mp_bridge_parapet", 1.6, par, "side")
            if len(piers):
                on_mesh(cxy[0], cxy[1], "mp_road_wall", 1.6, piers, "side")
            net.deck_tops.append(top)
            foot = b["foot"]
            if hasattr(net, "deck_feet"):
                net.deck_feet.append((s["kind"], foot))
            kt = cKDTree(P)
            carve(foot, lambda x, y, kt=kt, z=z: z[kt.query(np.column_stack([x, y]))[1]])
        # checks for the review: deck against the 3D line of swissTLM3D (on a bridge its height is the
        # deck's), steepest grade, grade change where the deck meets the approaches
        ztlm = net.z_tlm[a:a + n] if getattr(net, "z_tlm", None) is not None else np.full(n, np.nan)
        Pl = np.column_stack([st_x[a:a + n], st_y[a:a + n]])
        ss = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Pl, axis=0), axis=1))]
        z = z_line if len(z_line) == n else z[:n]
        grade = np.gradient(z, ss) if n > 1 and ss[-1] > 0 else np.zeros(n)
        g_in = net.g[a - 1] if a > 0 and net.seg[a - 1] != s["id"] else np.nan
        flags = []
        dtlm = float(np.nanmax(np.abs(z - ztlm))) if np.isfinite(ztlm).any() else np.nan
        if np.isfinite(dtlm) and dtlm > 1.0:
            flags.append("tlm")
        if np.abs(grade).max() > (0.15 if s["kind"] == "road" else 0.3):
            flags.append("steep")
        if clear.min() < -0.5 and typ == "open":
            flags.append("terrain")
        flags += notes
        records.append({"tlm": s["tlm"], "seg": s["id"], "class": s["class"], "name": s["name"],
                        "dz_tlm_m": round(dtlm, 2) if np.isfinite(dtlm) else None,
                        "max_grade": round(float(np.abs(grade).max()), 3), "flags": flags,
                        "x": round(float(cxy[0]), 1), "y": round(float(cxy[1]), 1),
                        "length_m": round(s["length"], 1), "width_m": round(2 * hw if b["lr"] is None else float(np.median(b["lr"][0] + b["lr"][1])), 1),
                        "z_ends": [round(float(z[0]), 2), round(float(z[-1]), 2)],
                        "max_height_m": round(float(clear.max() + SLAB), 1), "auto_type": typ,
                        "override": {k: v for k, v in o.items() if k in ("z0", "z1", "profile", "type", "skip", "deck", "width")}})
    for top, sides, par in corners(todo, ground, net) if ZONE else ():
        cxy = par[0, 0]
        print("bridges: a corner between two decks closed at %d, %d" % tuple(cxy[:2]), flush=True)
        if len(top):
            on_mesh(cxy[0], cxy[1], "mp_road_asphalt", ASPHALT_TILE, top, "top")
            net.deck_tops.append(top)
        on_mesh(cxy[0], cxy[1], "mp_road_wall", 1.6, sides, "side")
        on_mesh(cxy[0], cxy[1], "mp_bridge_parapet", 1.6, par, "side")
    if ZONE and "roads" in _edges:
        on = parapets_on([todo[i] for i in plain], net, ground, *_edges["roads"])
        for par in on:
            on_mesh(par[0, 0, 0], par[0, 0, 1], "mp_bridge_parapet", 1.6, par, "side")
        print("bridges: parapets that go on along the road before the deck:", [tuple(int(v) for v in p[0, 0, :2]) for p in on], flush=True)
    for i, j in twins:                                 # v3.0: the deck between two twin decks
        med = median_geometry(todo[i], todo[j], [b["foot"] for k, b in enumerate(todo) if k not in (i, j)
                                                 and b["s"]["kind"] == "road" and b["foot"].distance(todo[i]["foot"]) < 50] if ZONE else ())
        if med is None:
            continue
        top, sides, foot, zf = med
        cxy = np.array(foot.centroid.coords[0])
        on_mesh(cxy[0], cxy[1], "mp_road_asphalt" if slip_road(todo[i], todo[j]) else "mp_sidewalk", ASPHALT_TILE, top, "top")
        on_mesh(cxy[0], cxy[1], "mp_road_wall", 1.6, sides, "side")
        net.deck_tops.append(top)
        if hasattr(net, "deck_feet"):
            net.deck_feet.append(("road", foot))
        carve(foot, zf)
    for k, (foot, ids) in enumerate(sdecks):           # v3.1: the decks on the survey's outline
        mine = [b for b in todo if b["survey"] == k]
        if not mine:
            continue
        P_l = np.vstack([b["P"] for b in mine])
        z_l = np.concatenate([b["z"] for b in mine])
        zf, info = survey_height(foot, ground, P_l, z_l, surface=surface)
        kind = "road" if any(b["s"]["kind"] == "road" for b in mine) else "path"
        top, sides, par = survey_geometry(foot, zf, ground, kind)
        mat_top = next((b["mat_top"] for b in mine if b["s"]["kind"] == kind), mine[0]["mat_top"])
        cxy = np.array(foot.centroid.coords[0])
        on_mesh(cxy[0], cxy[1], mat_top, ASPHALT_TILE if mat_top in ("mp_road_asphalt", "mp_path_paved") else 1.25, top, "top")
        on_mesh(cxy[0], cxy[1], "mp_road_wall", 1.6, sides, "side")
        if len(par):
            on_mesh(cxy[0], cxy[1], "mp_bridge_parapet", 1.6, par, "side")
        net.deck_tops.append(top)
        if hasattr(net, "deck_feet"):
            net.deck_feet.append((kind, foot))
        carve(foot, zf)
        info.update(area_m2=round(foot.area, 1), parapet_tris=len(par))
        print("survey deck", [b["s"]["tlm"] for b in mine], info, flush=True)
        for r in records:
            if r["seg"] in ids:
                r["survey"] = info
    return records


def _side(b, sign):
    """m from the line of deck b to its left (sign 1) or right edge: one number, or (n, 1) per station."""
    return b["hw"] if b.get("lr") is None else b["lr"][0 if sign > 0 else 1][:, None]


def _laid(b, todo, share=0.9):
    """Do the road decks beside the deck b, at its height, cover it already?"""
    c = b["P"][len(b["P"]) // 2]
    near = [t["foot"] for t in todo if t is not b and t["s"]["kind"] == "road" and t["foot"].distance(b["foot"]) < 0.1
            and t["s"]["length"] > network.LINK_MAX
            and abs(t["z"][np.argmin(np.hypot(*(t["P"] - c).T))] - b["z"][len(b["P"]) // 2]) < TWIN_DZ]
    return bool(near) and shapely.union_all(near).intersection(b["foot"]).area >= share * b["foot"].area


def _below(t, b):
    """Does the deck t pass under the deck b?"""
    c = shapely.intersection(t["foot"], b["foot"]).centroid
    if c.is_empty:
        return False
    z = [q["z"][np.argmin(np.hypot(q["P"][:, 0] - c.x, q["P"][:, 1] - c.y))] for q in (t, b)]
    return z[0] < z[1] - 2.0


def _either(a, b):
    return a if b is None else b if a is None else tuple(p | q for p, q in zip(a, b))


def _low(beside, side, ground):
    """What lies under the edge of a deck: the ground, or the road just outside it where that is lower (the terrain model has the
    foot of the wall there, half a metre under the deck, and the road was 2 m lower: no parapet, Paradiso)."""
    return ground if beside is None else np.minimum(ground, beside[side])


def no_parapet_at_joins(todo, net, ground=None):
    """No parapet where a deck and another deck, or a road, are one surface: a lane that joins on the bridge had the
    parapets of both decks across it (v3.8, the slip road onto the A2 viaduct at Lugano Sud). Marks (joins) the
    stations whose edge lies on, or within JOIN_NEAR m of, a deck or a road less than JOIN_DZ m higher or lower."""
    from scipy.spatial import cKDTree
    feet = shapely.STRtree([b["foot"] for b in todo]) if todo else None
    for me in todo:                                          # a footbridge laid over the edge of a road's deck too
        masks, low = [], []
        for sign in (1.0, -1.0):
            E = me["P"] + me["N"] * _side(me, sign) * sign
            hit, zb = np.zeros(len(E), bool), np.full(len(E), np.inf)
            for off in (-PARAPET_W, 0.1, JOIN_NEAR):
                # two decks out of one node share their outer edge for some stations: each found the other just inside it, none
                # had the parapet there (Lugano Sud, 2026-12-29). What goes on outside the edge is found at JOIN_NEAR
                if ZONE and off < JOIN_NEAR:
                    continue
                Q = E + me["N"] * sign * off
                p, d = feet.query(shapely.points(Q), predicate="intersects")
                for j in np.unique(d):
                    tw = todo[int(j)]
                    if tw is me or tw["s"]["kind"] != "road":
                        continue
                    k = p[d == j]
                    z = tw["z"][cKDTree(tw["P"]).query(Q[k])[1]]
                    hit[k] |= np.abs(z - me["z"][k]) < JOIN_DZ
                if off <= 0 or getattr(net, "ptree", None) is None or not hasattr(net, "heights"):
                    continue
                p, d = net.ptree.query(shapely.points(Q), predicate="intersects")
                k = np.array([net.polys[int(i)]["cls"] in ("road", "strip_road") for i in d], bool)
                if len(k) and k.any():
                    p, d = p[k], d[k]
                    z = net.heights(Q[p, 0], Q[p, 1], d)
                    np.fmin.at(zb, p, z)
                    known = p[np.isfinite(z) & (np.abs(np.nan_to_num(z) - me["z"][p]) >= JOIN_DZ)]      # another level, known
                    hit[p] |= np.abs(np.nan_to_num(z, nan=1e9) - me["z"][p]) < JOIN_DZ
                    p = np.unique(p[~hit[p]])
                    if ZONE and len(p):                     # a sliver of the survey's polygon beside the deck is no carriageway: no
                        far = shapely.points(E[p] + me["N"][p] * sign * CORNER_ROAD)     # parapet stood there (Chiasso Centro)
                        on = [np.unique(q) for q in (feet.query(far, predicate="intersects")[0], net.ptree.query(far, predicate="intersects")[0])]
                        p = p[np.union1d(*on).astype(int)]
                        p = np.setdiff1d(p, known)
                    if ground is not None and len(p):       # the carriageway between two decks has no line of its own
                        z = net.between_decks(Q[p, 0], Q[p, 1], ground(Q[p, 0], Q[p, 1]))
                        hit[p] |= np.abs(np.nan_to_num(z, nan=1e9) - me["z"][p]) < JOIN_DZ
            masks.append(hit)
            low.append(zb)
        me["joins"] = tuple(masks)
        if ZONE:
            me["beside"] = tuple(low)


def no_stubs(todo, ground):
    """A piece of parapet less than STUB m long that no other one goes on from, over a drop of less than STUB_DROP m, stood as a
    block at the side of the lane (a car ended on one at Lugano Sud, 2026-12-29): marked as joined. One that covers the
    whole edge of its deck stays (a culvert). Returns how many."""
    runs = []
    for b in todo:
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(b["P"], axis=0), axis=1))]
        no = _either(b.get("no_parapet"), b.get("joins"))
        for side, sign in ((0, 1.0), (1, -1.0)):
            E = b["P"] + b["N"] * _side(b, sign) * sign
            drop = b["z"] - _low(b.get("beside"), side, ground(E[:, 0], E[:, 1]))
            for a, c in parapet_runs(b["z"], b["z"] - drop, s, None if no is None else no[side]):
                runs.append(dict(b=b, side=side, a=a, c=c, m=s[c - 1] - s[a], ends=E[[a, c - 1]], drop=drop[a:c].max(), whole=a == 0 and c == len(E)))
    out = 0
    if not runs:
        return out
    tree = cKDTree(np.array([e for q in runs for e in q["ends"]]))
    for i, q in enumerate(runs):
        on = {j // 2 for lst in tree.query_ball_point(q["ends"], JOIN_NEAR) for j in lst} - {i}
        if q["whole"] or q["drop"] >= STUB_DROP or q["m"] + sum(runs[j]["m"] for j in on) >= STUB or q["b"].get("joins") is None:
            continue
        q["b"]["joins"][q["side"]][q["a"]:q["c"]] = True
        out += 1
    return out


def parapets_on(todo, net, ground, lx, lt, lp, roads):
    """The parapet of a deck along a lower road goes on with the road before the deck, on the border of the two, until the lower one is
    less than ON_DROP m below (Lugano Sud: 9 m of a ledge up to 0.9 m stood open between the deck and the survey's wall).
    It comes down to ON_LOW m at its end. [triangles] of each."""
    at = {}
    for s in net.segs:
        if s["kind"] == "road" and not s["bridge"] and s["n"] >= 3:
            for e in (0, 1):
                at.setdefault(s["nodes"][-e], []).append((s, e))
    out = []
    for b in todo:
        if b["s"]["kind"] != "road" or b.get("beside") is None or b.get("top") is None:
            continue
        sd = np.r_[0, np.cumsum(np.linalg.norm(np.diff(b["P"], axis=0), axis=1))]
        no = _either(b.get("no_parapet"), b.get("joins"))
        for side, sign in ((0, 1.0), (1, -1.0)):
            D = b["P"] + b["N"] * _side(b, sign) * sign
            runs = parapet_runs(b["z"], _low(b["beside"], side, ground(D[:, 0], D[:, 1])), sd, None if no is None else no[side])
            for end in (0, 1):
                i, j = (-1, -2) if end else (0, 1)
                if not any((c == len(D)) if end else (a == 0) for a, c in runs) or not np.isfinite(b["beside"][side][i]):
                    continue
                way = (b["P"][i] - b["P"][j]) / max(np.linalg.norm(b["P"][i] - b["P"][j]), 1e-9)
                for s, e in at.get(b["s"]["nodes"][-end], []):
                    k = np.arange(s["first"], s["first"] + s["n"])[::-1 if e else 1]
                    P = np.column_stack([net.x[k], net.y[k]])
                    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
                    P, k = P[arc < ON_ROAD], k[arc < ON_ROAD]
                    if len(P) < 3 or np.linalg.norm(P[0] - b["P"][i]) > 0.5 or (P[1] - P[0]) @ way < 0.9 * np.linalg.norm(P[1] - P[0]):
                        continue
                    T = np.gradient(P, axis=0)
                    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
                    n0 = np.column_stack([-T[:, 1], T[:, 0]])
                    n0 = n0 if n0[0] @ b["N"][i] * sign > 0 else -n0          # to the lower road
                    w = network.step_beside(P, n0, net.z[k], network.polygon_at(P, roads), lx, lt, lp, roads)[:, 0]
                    E = P + n0 * np.where(np.isfinite(w), w, 0.0)[:, None]
                    z = [_road_at(net, E - n0 * 0.5), _road_at(net, E + n0 * 0.5)]      # the two carriageways at their border
                    ok = np.isfinite(w) & (z[0] - z[1] > ON_DROP)
                    ok[0] = True                                                          # the deck's own end
                    m = int(np.argmin(ok)) if not ok.all() else len(ok)
                    if m < 2:
                        continue
                    E, n0, h, zt = E[:m], n0[:m], np.full(m, PARAPET), z[0][:m]
                    E[0], zt[0], h[-1] = D[i], b["z"][i], ON_LOW
                    if np.linalg.norm(E[1] - E[0]) > 2 * network.STEP + 1.0:
                        continue
                    out.append(_wall(E, E - n0 * PARAPET_W, zt, h, n0))
                    break
    return out


def _road_at(net, Q):
    """The height of the road's surface at the points Q, NaN where there is none."""
    z = np.full(len(Q), np.nan)
    p, d = net.ptree.query(shapely.points(Q), predicate="intersects")
    k = np.array([net.polys[int(i)]["cls"] in ("road", "strip_road") for i in d], bool)
    if len(k) and k.any():
        np.fmin.at(z, p[k], net.heights(Q[p[k], 0], Q[p[k], 1], d[k]))
    return z


def _wall(E, I, z, h, n, foot=0.3):
    """Triangles of a low wall between its outer line E and its inner one I, h m high over z, n: out of it, its foot in the ground."""
    up, par = np.array([0, 0, 1.0]), []
    o, i = np.column_stack([E, z]), np.column_stack([I, z])
    lo, hi = np.array([0, 0, foot]), np.column_stack([0 * h, 0 * h, h])
    for a in range(len(E) - 1):
        c = a + 1
        par += [_quad(o[a] - lo, o[c] - lo, o[c] + hi[c], o[a] + hi[a], np.r_[n[a], 0.0]),
                _quad(i[a] - lo, i[c] - lo, i[c] + hi[c], i[a] + hi[a], np.r_[-n[a], 0.0]),
                _quad(o[a] + hi[a], o[c] + hi[c], i[c] + hi[c], i[a] + hi[a], up)]
    par.append(_quad(o[-1] - lo, i[-1] - lo, i[-1] + hi[-1], o[-1] + hi[-1], np.r_[E[-1] - E[-2], 0.0]))
    return np.concatenate(par)


def twin_pairs(todo):
    """Pairs (i, j) of road decks side by side (less than TWIN_GAP m apart, directions within TWIN_ANGLE degrees,
    alongside each other over most of the shorter one); marks on every deck the stations of the side that faces
    its twin (no_parapet) and the twin's name (twin_of)."""
    pairs = []
    for i, bi in enumerate(todo):
        for j in range(i + 1, len(todo)):
            bj = todo[j]
            if bi["s"]["kind"] != "road" or bj["s"]["kind"] != "road":
                continue
            if bi["foot"].distance(bj["foot"]) > TWIN_GAP:
                continue
            di, dj = bi["P"][-1] - bi["P"][0], bj["P"][-1] - bj["P"][0]
            c = abs(np.dot(di, dj)) / max(np.linalg.norm(di) * np.linalg.norm(dj), 1e-9)
            if c < np.cos(np.radians(TWIN_ANGLE)):
                continue
            short = bi if len(bi["P"]) and np.linalg.norm(di) <= np.linalg.norm(dj) else bj
            other = bj if short is bi else bi
            band = other["foot"].buffer(TWIN_GAP + short["hw"] + 0.5)
            if shapely.LineString(short["P"]).intersection(band).length < 0.6 * shapely.LineString(short["P"]).length:
                continue
            pairs.append((i, j))
    for i, j in pairs:
        for me, tw in ((todo[i], todo[j]), (todo[j], todo[i])):
            P, N = me["P"], me["N"]
            masks = []
            for sign in (1.0, -1.0):
                E = P + N * _side(me, sign) * sign
                probe = E + N * sign * (TWIN_GAP / 2)
                d = shapely.distance(tw["foot"], shapely.points(probe))
                near = d <= TWIN_GAP / 2 + 0.5
                if ZONE:                                # a deck 5 m lower is no twin: the median between them stood across the
                    k = cKDTree(tw["P"]).query(E)[1]    # lane that runs there (Goeschenen, 2026-12-25)
                    near &= np.abs(tw["z"][k] - me["z"]) <= TWIN_DZ
                    ray = shapely.linestrings(np.stack([E + N * sign * JOIN_NEAR, E + N * sign * (TWIN_GAP + 0.5)], 1))     # and the twin lies on that side:
                    near &= shapely.intersects(tw["foot"], ray)      # the outer edge of a ramp near its end had no parapet (Chiasso Centro)
                masks.append(near)
            prev = me.get("no_parapet")
            me["no_parapet"] = tuple(m | p for m, p in zip(masks, prev)) if prev is not None else tuple(masks)
            me.setdefault("twin_of", []).append(tw["s"]["tlm"])
    return pairs


def slip_road(bi, bj):
    """Are two twin decks those of a road and a lane that leaves it (Ticino zones)?"""
    return bool(ZONE) and bi["s"].get("class") != bj["s"].get("class")


def median_geometry(bi, bj, others=()):
    """(top triangles, side and underside triangles, footprint, height function) of the deck that closes the gap
    between the twin decks bi and bj: the hull of their edges that face each other less the decks, MEDIAN_KERB m
    over them. others: the footprints of decks that stay free (Ticino zones). Between a lane and its slip road the gap is
    carriageway, level with them (a kerbed slab lay on the exit of the Monte Ceneri, 2026-12-25)."""
    kerb = 0.0 if slip_road(bi, bj) else MEDIAN_KERB
    E = []                                             # the edges of the two decks that face each other
    for b in (bi, bj):
        for side, sign in ((0, 1.0), (1, -1.0)):
            m = b["no_parapet"][side]
            if m.any():
                E.append(b["P"][m] + b["N"][m] * (_side(b, sign) * np.ones((len(m), 1)))[m] * sign)
    if len(E) < 2:
        return None
    hull = shapely.MultiPoint(np.vstack(E)).convex_hull
    gap = hull.difference(bi["foot"]).difference(bj["foot"])
    if ZONE:                                           # in a bend the hull reaches past the outer deck: a shelf up to 15 m wide
        both = bi["foot"].union(bj["foot"])            # along the viaducts of the Leventina (2026-12-25)
        r = 0.5 * TWIN_GAP + 0.3
        gap = gap.intersection(both.buffer(r, quad_segs=4).buffer(-r - 0.02, quad_segs=4))
    if len(others):
        gap = gap.difference(shapely.union_all(others))
    # no slivers along the decks (in the zones round joins inwards: with mitred ones GEOS can lose a whole piece)
    gap = (gap.buffer(-0.05) if ZONE else gap.buffer(-0.05, join_style="mitre")).buffer(0.05, join_style="mitre")
    if gap.is_empty:
        return None
    parts = [g for g in getattr(gap, "geoms", [gap]) if g.geom_type == "Polygon" and g.area > 1.0]
    if not parts:
        return None
    foot = max(parts, key=lambda g: g.area)
    PZ = np.vstack([np.column_stack([b["P"], b["z"]]) for b in (bi, bj)])
    from scipy.spatial import cKDTree
    kt = cKDTree(PZ[:, :2])

    def zf(x, y):
        d, k = kt.query(np.column_stack([np.atleast_1d(x), np.atleast_1d(y)]), k=min(4, len(PZ)))
        w = 1.0 / np.maximum(d, 0.1)
        return (PZ[k, 2] * w).sum(1) / w.sum(1)
    tris = shapely.constrained_delaunay_triangles(foot)
    top, sides = [], []
    for t in getattr(tris, "geoms", []):
        q = np.array(t.exterior.coords[:3])
        zz = zf(q[:, 0], q[:, 1])
        T = np.column_stack([q, zz + kerb])[None]
        n = np.cross(T[0, 1] - T[0, 0], T[0, 2] - T[0, 0])
        if n[2] < 0:
            T = T[:, ::-1]
        top.append(T)
        B = np.column_stack([q, zz - SLAB])[None]
        if np.cross(B[0, 1] - B[0, 0], B[0, 2] - B[0, 0])[2] > 0:
            B = B[:, ::-1]
        sides.append(B)
    ring = np.array(foot.exterior.coords)
    zr = zf(ring[:, 0], ring[:, 1])
    c = np.array(foot.centroid.coords[0])
    for k in range(len(ring) - 1):
        a, b_ = ring[k], ring[k + 1]
        out = np.r_[(a + b_) / 2 - c, 0.0]
        sides.append(_quad(np.r_[a, zr[k] + kerb], np.r_[b_, zr[k + 1] + kerb], np.r_[b_, zr[k + 1] - SLAB],
                           np.r_[a, zr[k] - SLAB], out))
    cat = lambda L_: np.concatenate(L_) if L_ else np.zeros((0, 3, 3))
    return cat(top), cat(sides), foot, zf


def save_records(records, reviewed=None):
    """ponti.json: the bridge list with the manual corrections kept."""
    old = load_overrides()
    out = []
    for r in sorted(records, key=lambda r: -r["length_m"]):
        o = old.get(r["tlm"], {})
        e = dict(r)
        e.pop("override", None)
        for k in ("z0", "z1", "profile", "type", "skip", "deck", "width", "note", "checked"):
            if k in o:
                e[k] = o[k]
        out.append(e)
    json.dump({"note": "Bridges of the v2.0 network (bridges.py). Manual corrections: z0/z1 (deck height at "
                       "the ends, m), profile 'straight', type 'open'|'culvert', skip true, deck 'survey', width (m, the "
                       "carriageway, v3.1); note, checked.",
               "ponti": out}, open(PONTI, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
