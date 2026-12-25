"""The signs and the furniture of the motorways (Ticino zones, v3.8). Up to v3.7 they had asphalt, paint and rails.

From the motorways and ramps of OpenStreetMap (one way per carriageway, in the direction of the traffic; the names and
numbers of the exits on the motorway_junction nodes, what the signs say in destination=*):
- before every exit the green boards of the Swiss motorways: one beside the carriageway 1000 m and one 500 m before it,
  with the exit's number and name; over the carriageway at the exit a gantry with the panel of the motorway going on and
  that of the exit; in the gore between the two the arrow "Uscita" and the chevrons;
- the speed limit on both sides after every entry and at the start of a stretch, that of OSM where it is a number, else
  the general one (120, 100 on a trunk motorway); the limit of the ramp at its start;
- 4.01 (motorway) where a ramp enters from the other roads, 2.02 (no entry) seen from the end of an exit;
- delineators every 50 m on both sides, an SOS post every 1500 m.
Everything stands beside the asphalt as built (the road faces of the level), behind the guard rail; what finds no room
within SLIDE m is left out. Meshes in MissionGroup/props/motorway.

A finishing step of build_level.py (FINISH, after direction_signs), zones only; alone: --finish motorway
"""
import json, os, tempfile, time
import numpy as np

import bng
import osm
import signs_ch
from config import LEVEL_NAME
from road_mesh import TriSurface

L = f"/levels/{LEVEL_NAME}"
DIR = f"levels/{LEVEL_NAME}/art/shapes/signs/motorway"
GREEN, WHITE, BLACK = (0, 128, 62), (250, 250, 248), (18, 18, 18)
MAIN = ("motorway", "trunk")
LINK = ("motorway_link", "trunk_link")
BOARDS = (1000.0, 500.0)
SLIDE = 80.0                # m a sign may move along the road to find its place (off a bridge, off another road)
BEHIND = 1.5                # m from the asphalt to the pole (the rail stands in between)
DELINEATOR, SOS = 50.0, 1500.0
GANTRY_CLEAR = 5.6          # m under the panels
GANTRY_MAX = 32.0           # m, a wider carriageway gets its boards on the side
LEVEL_DZ = 2.0
DEFAULT = {"motorway": 120, "trunk": 100, "motorway_link": 60, "trunk_link": 60}
# where a motorway leads, by its number: (towards growing northing, towards falling northing) / (east, west)
LEADS = {"A2": ("Bellinzona;S. Gottardo", "Chiasso;Milano"), "A13": ("S. Bernardino;Coira", "Bellinzona;Locarno")}


# ------------------------------------------------------------------ pictures
def _fit(c, x0, x1, cy, s, h, fg):
    c.text((x0 + x1) / 2, cy, s, h, fg, max_w=(x1 - x0))


def number(c, x, y, w, h, ref):
    """The number of an exit: a white field with the fork and the number."""
    c.rect(x, y, x + w, y + h, WHITE, radius=h * 0.18)
    m = x + h * 0.55
    c.line([(m, y + h * .82), (m, y + h * .2)], BLACK, h * .1)
    c.line([(m, y + h * .62), (m + h * .32, y + h * .26)], BLACK, h * .1)
    c.text(x + w - (w - h) / 2 - h * 0.02, y + h / 2, ref, h * 0.55, BLACK, max_w=w - h * 1.15)


def panel(lines, ref=None, road=None, arrow=None, below=None, w=512, row=74):
    """A green panel: the exit's number or the motorway's (road) on top, the places, an arrow ("up", "right"), a distance."""
    top = row if ref or road else 0
    foot = row if below or arrow == "right" else 0
    h = int(28 + top + row * len(lines) + foot)
    c = signs_ch.Canvas(w, h)
    c.rect(0, 0, w, h, WHITE, radius=16)
    c.rect(5, 5, w - 5, h - 5, GREEN, radius=13)
    y = 14
    if ref:
        number(c, 24, y + 8, 150, row - 14, ref)
    if road:
        c.rect(24, y + 8, 150, y + row - 6, (200, 24, 32), radius=9)
        c.text(87, y + 8 + (row - 14) / 2, road, row * .42, WHITE, max_w=104)
    if arrow == "up":
        ax = w - 74
        c.line([(ax, h - 24), (ax, 60)], WHITE, 17)
        c.poly([(ax, 20), (ax - 34, 74), (ax + 34, 74)], WHITE)
    y += top
    right = w - 126 if arrow == "up" else w - 26
    for s in lines:
        f = signs_ch._font(row * .5 * 1.38 * signs_ch.SS)
        l, _, r, _ = f.getbbox(s)
        tw = min((r - l) / signs_ch.SS, right - 26)
        c.text(26 + tw / 2, y + row / 2, s, row * .5, WHITE, max_w=right - 26)
        y += row
    if arrow == "right":
        x0, x1, yy = w - 190, w - 40, y + row * .8
        c.line([(x0, yy), (x1 - 34, y + row * .22)], WHITE, 15)
        c.poly([(x1, y), (x1 - 58, y + 8), (x1 - 26, y + 50)], WHITE)
    if below:
        c.text(26 + 90, y + row / 2 - 4, below, row * .44, WHITE, max_w=200)
    return c.done()


def exit_arrow():
    c = signs_ch.Canvas(384, 160)
    c.poly([(2, 2), (300, 2), (382, 80), (300, 158), (2, 158)], WHITE)
    c.poly([(9, 9), (296, 9), (371, 80), (296, 151), (9, 151)], GREEN)
    c.text(155, 80, "Uscita", 66, WHITE, max_w=250)
    return c.done()


def chevrons():
    c = signs_ch.Canvas(256, 256)
    c.rect(0, 0, 256, 256, BLACK)
    for k in range(-1, 3):
        y = k * 96
        c.poly([(128, y), (256, y + 100), (256, y + 148), (128, y + 48), (0, y + 148), (0, y + 100)], WHITE)
    return c.done()


def start_sign():
    """4.01: two carriageways and the bridge over them."""
    c = signs_ch.Canvas(256, 256)
    c.rect(0, 0, 256, 256, WHITE, radius=12)
    c.rect(5, 5, 251, 251, GREEN, radius=9)
    for s in (-1, 1):
        m = 128
        c.poly([(m + s * 10, 226), (m + s * 72, 226), (m + s * 34, 40), (m + s * 6, 40)], WHITE)
    c.rect(26, 92, 230, 116, WHITE)
    c.rect(26, 88, 230, 92, GREEN)
    c.rect(26, 116, 230, 121, GREEN)
    return c.done()


def sos_sign():
    c = signs_ch.Canvas(256, 256)
    c.rect(0, 0, 256, 256, (232, 92, 16), radius=10)
    c.text(128, 128, "SOS", 104, WHITE, max_w=220)
    return c.done()


# ------------------------------------------------------------------ the plan
def places_of(v):
    """The first two places of a destination value, as they stand on the sign."""
    out = [p.strip() for p in v.replace("|", ";").split(";") if p.strip()]
    short = {"San Gottardo": "S. Gottardo", "San Bernardino": "S. Bernardino"}
    seen = []
    for p in out:
        p = short.get(p, p)
        if p not in seen:
            seen.append(p)
    return seen[:2]


class Ways:
    """The one-way motorway ways of OSM as chains of nodes."""

    def __init__(self, ways, nodes):
        self.w = [w for w in ways if w["tags"].get("highway") in MAIN + LINK and len(w["nodes"]) == len(w["xy"])
                  and (w["tags"].get("highway") != "trunk" or w["tags"].get("motorroad") == "yes")
                  and (w["tags"].get("oneway") in ("yes", "1", "true") or w["tags"]["highway"] == "motorway")]
        self.main = [w["tags"]["highway"] in MAIN for w in self.w]
        self.tunnel = [w["tags"].get("tunnel", "no") != "no" for w in self.w]
        self.first, self.last = {}, {}
        for k, w in enumerate(self.w):
            self.first.setdefault(w["nodes"][0], []).append(k)
            self.last.setdefault(w["nodes"][-1], []).append(k)
        self.name = {n["id"]: n["tags"] for n in nodes if n["tags"].get("highway") == "motorway_junction"}

    def back(self, k, s, dist):
        """[(way, m along it)] walking dist m back from s m along way k over the main carriageway; None if it ends."""
        for _ in range(200):
            if s >= dist:
                return k, s - dist
            dist -= s
            prev = [j for j in self.last.get(self.w[k]["nodes"][0], []) if self.main[j]]
            if not prev:
                return None
            k = prev[0]
            s = self.w[k]["line"].length
        return None

    def before(self, k, s, dist):
        """back(), and out of a tunnel on the way: (way, m along it, metres to the exit)."""
        for d in np.arange(dist, dist + 2500.0, 50.0):
            hit = self.back(k, s, d)
            if hit is None:
                return None
            if not self.tunnel[hit[0]]:
                return hit + (d if d == dist else round((d + 30.0) / 100.0) * 100.0,)
        return None

    def at(self, k, s):
        """(point, direction) s m along way k."""
        ln = self.w[k]["line"]
        s = float(np.clip(s, 0, ln.length))
        a, b = ln.interpolate(max(s - 3.0, 0)), ln.interpolate(min(s + 3.0, ln.length))
        p = ln.interpolate(s)
        t = np.array([b.x - a.x, b.y - a.y])
        return np.array([p.x, p.y]), t / max(np.hypot(*t), 1e-9)

    def exits(self):
        """[(main way ending or passing there, m along it, link way, tags of the junction)]."""
        out = []
        for k, w in enumerate(self.w):
            if not self.main[k]:
                continue
            d = np.r_[0, np.cumsum(np.hypot(*np.diff(w["xy"], axis=0).T))]
            for i, n in enumerate(w["nodes"]):
                if i == 0 and any(self.main[j] for j in self.last.get(n, [])):
                    continue                             # counted on the way before
                for j in self.first.get(n, []):
                    if not self.main[j]:
                        out.append((k, float(d[i]), j, self.name.get(n, {})))
        return out

    def entries(self):
        """[(main way, m along it)] where a ramp comes in."""
        out = []
        for k, w in enumerate(self.w):
            if self.main[k]:
                d = np.r_[0, np.cumsum(np.hypot(*np.diff(w["xy"], axis=0).T))]
                out += [(k, float(d[i])) for i, n in enumerate(w["nodes"]) if any(not self.main[j] for j in self.last.get(n, []))]
        return out

    def goes_to(self, k, s, tags_first=True):
        """What the motorway going on at way k says."""
        n = self.w[k]["nodes"][-1]
        nxt = [j for j in self.first.get(n, []) if self.main[j]]
        for j in [k] + nxt:
            v = self.w[j]["tags"].get("destination")
            if v and tags_first and j != k:
                return places_of(v)
        ref = self.w[k]["tags"].get("ref", "").replace(" ", "")
        if ref in LEADS:
            P = self.w[k]["xy"]
            a, b = P[0], P[-1]
            up = (b[1] > a[1]) if ref == "A2" else (b[0] > a[0])
            return places_of(LEADS[ref][0 if up else 1])
        return []


def limit(tags):
    v = str(tags.get("maxspeed", ""))
    return int(v) if v.isdigit() else DEFAULT[tags["highway"]]


# ------------------------------------------------------------------ the place of a sign
class Road:
    """The asphalt as built: where the carriageway round a point ends on either side."""

    def __init__(self, tops, terrain):
        self.S, self.ter = TriSurface(tops), terrain

    def across(self, p, t, reach=22.0):
        """(left, right) m to the edges of the asphalt round p (direction t) and its height; None off the road."""
        nrm = np.array([t[1], -t[0]])                      # right
        o = np.arange(-reach, reach + 0.01, 0.25)
        g = float(self.ter([p[0]], [p[1]])[0])
        near = np.arange(-3.0, 3.1, 0.5)
        h0 = self.S.height(p[0] + nrm[0] * near, p[1] + nrm[1] * near, "high")
        ok = np.flatnonzero(np.isfinite(h0))
        if not len(ok):
            return None
        m = ok[np.argmin(np.abs(near[ok]))]
        z = float(h0[m])
        # a road over this one: the lowest face over the ground when the highest is far over it
        if z - g > 3.0:
            low = self.S.height([p[0] + nrm[0] * near[m]], [p[1] + nrm[1] * near[m]], "low")[0]
            if np.isfinite(low) and z - low > 4.0:
                return None
        h = self.S.height(p[0] + nrm[0] * o, p[1] + nrm[1] * o, "near", zhint=np.full(len(o), z))
        on = np.isfinite(h) & (np.abs(h - z) < 1.2)
        i = int(np.argmin(np.abs(o - near[m])))
        if not on[i]:
            return None
        a = b = i
        while a > 0 and on[a - 1] and abs(h[a - 1] - h[a]) < 0.12:
            a -= 1
        while b < len(o) - 1 and on[b + 1] and abs(h[b + 1] - h[b]) < 0.12:
            b += 1
        if a == 0 or b == len(o) - 1:
            return None
        return float(o[a]), float(o[b]), z

    def free(self, q, z, r=0.5):
        """No asphalt at the height z round q, and ground to stand on not far under it."""
        a = np.linspace(0, 2 * np.pi, 7)[:-1]
        x, y = np.r_[q[0], q[0] + r * np.cos(a)], np.r_[q[1], q[1] + r * np.sin(a)]
        h = self.S.height(x, y, "near", zhint=np.full(len(x), z))
        if (np.isfinite(h) & (np.abs(h - z) < 3.0)).any():
            return False
        g = float(self.ter([q[0]], [q[1]])[0])
        return -5.0 < g - z < 3.5


def tangent_right(t):
    return np.array([t[1], -t[0]])


class Yard:
    """Collects the meshes."""

    def __init__(self):
        self.mb, self.files, self.mats, self.made = bng.MeshBuilder(), {}, {}, {}

    def picture(self, key, img, lit=False):
        import signs_net
        if key in self.made:
            return self.made[key]
        col, op = signs_net.rgba_files(img)
        c, o = f"{DIR}/{key}_b.color.png", f"{DIR}/{key}_o.data.png"
        self.files[c], self.files[o] = col, op
        self.mats[f"mp_mw_{key}"] = bng.material(f"mp_mw_{key}", "/" + c, roughness=0.35, alpha_test=100, ground_type="METAL",
                                                 detail={"opacityMap": "/" + o})
        self.made[key] = f"mp_mw_{key}"
        return self.made[key]

    def solid(self, mat, T):
        self.mb.add(mat, T, normals=bng.flat_normals_soup(T))

    def plate(self, mat, c, nrm, zc, w, h, off=0.09):
        import signs_net
        F, uv = signs_net.plate_quads(c, nrm, zc, w, h, off=off)
        self.mb.add(mat, F, uvs=uv, normals=np.repeat(np.r_[nrm, 0][None], 6, 0))
        B = F[::-1] - np.r_[nrm * 0.02, 0]
        self.mb.add("mp_mw_steel", B, normals=np.repeat(np.r_[-nrm, 0][None], 6, 0))

    def pole(self, q, z0, z1, r=0.05):
        import signs_net
        self.solid("mp_mw_steel", signs_net.tube(q, z0, z1, r=r))

    def beam(self, a, b, z0, z1, d, mat="mp_mw_steel"):
        """A box from a to b (2D), z0-z1 high, d m thick."""
        t = (b - a) / max(np.hypot(*(b - a)), 1e-9)
        n = np.array([-t[1], t[0]]) * d / 2
        c = [a + n, b + n, b - n, a - n]
        lo, hi = [np.r_[p, z0] for p in c], [np.r_[p, z1] for p in c]
        T = []
        for i in range(4):
            j = (i + 1) % 4
            T += [lo[j], lo[i], hi[i], lo[j], hi[i], hi[j]]
        T += [hi[3], hi[1], hi[0], hi[3], hi[2], hi[1], lo[0], lo[1], lo[3], lo[1], lo[2], lo[3]]
        T = np.array(T).reshape(-1, 3, 3)
        c0 = np.mean(lo + hi, axis=0)
        nr = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        out = ((T.mean(1) - c0) * nr).sum(1) < 0
        T[out] = T[out][:, ::-1]
        self.solid(mat, T.reshape(-1, 3))


def slides(d=SLIDE, step=10.0):
    yield 0.0
    for k in np.arange(step, d + 1, step):
        yield -k
        yield k


def side_place(road, W, k, s, side, span=0.0, slide=SLIDE):
    """(spot, z, direction, m along) beside way k near s: off the asphalt by BEHIND, free for `span` m outwards."""
    for ds in slides(slide):
        if W.tunnel[k]:
            return None
        if not 0 <= s + ds <= W.w[k]["line"].length:
            continue
        p, t = W.at(k, s + ds)
        e = road.across(p, t)
        if e is None:
            continue
        r = tangent_right(t)
        off = e[1] + BEHIND if side > 0 else e[0] - BEHIND
        q = p + r * off
        if all(road.free(q + r * side * x, e[2]) for x in np.arange(0, span + 0.1, 1.0)):
            return q, e[2], t, s + ds
    return None


def board(y, road, q, z, t, mat, w, h, side, foot=1.6):
    """A big panel on two posts, its inner edge at q, going outwards."""
    r = tangent_right(t) * side
    a, b = q + r * w * .18, q + r * w * .82
    for p in (a, b):
        g = float(road.ter([p[0]], [p[1]])[0])
        y.pole(p, min(g, z) - 0.4, z + foot + h, r=0.07)
    y.plate(mat, q + r * w / 2, -t, z + foot + h / 2, w, h)


def speed(y, road, W, k, s, v, rep, big=True):
    pl = signs_ch.plate("2.30", str(v), big=big)
    mat = y.picture("v%d" % v, pl.img)
    n = 0
    for side in (1, -1):
        hit = side_place(road, W, k, s, side, slide=60.0)
        if hit is None:
            continue
        q, z, t, _ = hit
        g = float(road.ter([q[0]], [q[1]])[0])
        y.pole(q, min(g, z) - 0.3, z + 2.1 + pl.h, r=0.038)
        y.plate(mat, q, -t, z + 2.1 + pl.h / 2, pl.w, pl.h, off=0.05)
        n += 1
    rep["limits"] += n


def gantry(y, road, W, k, s, panels, rep):
    """A portal over the carriageway with its panels [(material, w, h, "left"|"right")]; False where it does not fit."""
    for ds in slides(60.0):
        if W.tunnel[k]:
            return False
        if not 0 <= s + ds <= W.w[k]["line"].length:
            continue
        p, t = W.at(k, s + ds)
        e = road.across(p, t, reach=GANTRY_MAX)
        if e is None or e[1] - e[0] > GANTRY_MAX - 4.0:
            continue
        r = tangent_right(t)
        a, b = p + r * (e[0] - 1.1), p + r * (e[1] + BEHIND)
        if not (road.free(a, e[2], 0.3) and road.free(b, e[2], 0.4)):
            continue
        hi = max(h for _, _, h, _ in panels)
        z = e[2]
        zb = z + GANTRY_CLEAR + hi / 2 - 0.45
        for q in (a, b):
            g = float(road.ter([q[0]], [q[1]])[0])
            y.beam(q - t * 0.16, q + t * 0.16, min(g, z) - 0.5, zb + 0.9, 0.32)
        y.beam(a, b, zb, zb + 0.18, 0.18)
        y.beam(a, b, zb + 0.72, zb + 0.9, 0.18)
        n = max(int(np.hypot(*(b - a)) / 1.6), 2)
        for i in range(n + 1):
            q = a + (b - a) * i / n
            y.beam(q - r * 0.04, q + r * 0.04, zb + 0.1, zb + 0.8, 0.08)
        width = e[1] - e[0]
        for mat, w, h, where in panels:
            x = e[1] - w / 2 - 0.2 if where == "right" else e[0] + max(width * 0.32, w / 2 + 0.2)
            if where == "left" and len(panels) > 1:
                x = min(x, e[1] - sum(q[1] for q in panels) + w / 2 - 0.6)
            y.plate(mat, p + r * x, -t, z + GANTRY_CLEAR + h / 2, w, h, off=0.26)
        rep["gantries"] += 1
        return True
    return False


def slug(*v):
    return "".join(c if c.isalnum() else "_" for c in "_".join(str(x) for x in v if x)).lower()[:60]


def build(ways, nodes, road, y):
    W = Ways(ways, nodes)
    rep = {"ways": len(W.w), "exits": 0, "boards": 0, "gantries": 0, "limits": 0, "gores": 0, "starts": 0, "no_entry": 0,
           "delineators": 0, "sos": 0, "no_room": 0}
    for k, s, j, tags in W.exits():
        rep["exits"] += 1
        name, ref = tags.get("name"), tags.get("ref")
        dest = places_of(W.w[j]["tags"].get("destination", "")) or ([name] if name else [])
        if not dest:
            continue
        name = name or dest[0]
        told = set()
        for d in BOARDS:
            hit = W.before(k, s, d)
            if hit is None or hit[2] in told:
                continue
            d = hit[2]
            told.add(d)
            place = side_place(road, W, *hit[:2], 1, span=3.5)
            if place is None:
                rep["no_room"] += 1
                continue
            img = panel([name], ref=ref, below="%d m" % d)
            q, z, t, _ = place
            board(y, road, q, z, t, y.picture(slug("b", ref, name, int(d)), img), 4.0, 4.0 * img.height / img.width, 1)
            rep["boards"] += 1
        on = W.goes_to(k, s)
        ex = panel(dest, ref=ref, arrow="right")
        panels = [(y.picture(slug("x", ref, *dest), ex), 4.2, 4.2 * ex.height / ex.width, "right")]
        if on:
            road_ref = W.w[k]["tags"].get("ref", "").split(";")[0]
            st = panel(on, road=road_ref or None, arrow="up")
            panels.insert(0, (y.picture(slug("s", road_ref, *on), st), 4.2, 4.2 * st.height / st.width, "left"))
        nxt = [i for i in W.first.get(W.w[j]["nodes"][0], []) if W.main[i]]
        spots = [h for h in [W.back(k, s, 40.0), (k, s)] + [(i, 5.0) for i in nxt] if h is not None and not W.tunnel[h[0]]]
        if not any(gantry(y, road, W, *h, panels, rep) for h in spots):
            place = next((q for q in (side_place(road, W, *h, 1, span=3.5) for h in spots) if q is not None), None)
            if place is not None:
                q, z, t, _ = place
                m, w, h, _ = panels[-1]
                board(y, road, q, z, t, m, w, h, 1)
                rep["boards"] += 1
            else:
                rep["no_room"] += 1
        # the gore: the first free ground between the ramp and the motorway
        L_ = W.w[j]["line"]
        mains = [W.w[i]["line"] for i in ([k] + nxt)]
        for d in np.arange(20.0, min(L_.length, 260.0), 5.0):
            p, t = W.at(j, d)
            near = min(mains, key=lambda ln: ln.distance(_pt(p)))
            m = near.interpolate(near.project(_pt(p)))
            m = np.array([m.x, m.y])
            c = (p + m) / 2
            z = road.S.height([p[0]], [p[1]], "high")[0]
            if not np.isfinite(z) or np.hypot(*(p - m)) > 30.0:
                continue
            if road.free(c, z, 0.9):
                g = float(road.ter([c[0]], [c[1]])[0])
                for x in (-0.9, 0.9):
                    y.pole(c + tangent_right(t) * x, min(g, z) - 0.4, z + 2.9, r=0.045)
                y.plate(y.picture("uscita", exit_arrow()), c, -t, z + 2.45, 2.2, 0.92)
                y.plate(y.picture("chevrons", chevrons()), c, -t, z + 1.25, 1.3, 1.3)
                rep["gores"] += 1
                break
        # the ramp's own limit
        ln = L_.length
        if ln > 120.0:
            speed(y, road, W, j, 90.0, limit(W.w[j]["tags"]), rep, big=False)
    done = []

    def far(p, d):
        if any(np.hypot(*(p - q)) < d for q in done):
            return False
        done.append(p)
        return True
    for k, s in W.entries() + [(k, 60.0) for k in range(len(W.w)) if W.main[k] and not any(
            W.main[j] for j in W.last.get(W.w[k]["nodes"][0], []))]:
        k2, s2 = k, s + 150.0
        while s2 > W.w[k2]["line"].length:
            nxt = [j for j in W.first.get(W.w[k2]["nodes"][-1], []) if W.main[j]]
            if not nxt:
                break
            s2 -= W.w[k2]["line"].length
            k2 = nxt[0]
        s2 = min(s2, W.w[k2]["line"].length)
        if far(W.at(k2, s2)[0], 30.0):
            speed(y, road, W, k2, s2, limit(W.w[k2]["tags"]), rep)
    # a change of the limit along the motorway
    for k, w in enumerate(W.w):
        if W.main[k]:
            for j in W.last.get(w["nodes"][0], []):
                if W.main[j] and limit(W.w[j]["tags"]) != limit(w["tags"]) and far(W.at(k, 10.0)[0], 60.0):
                    speed(y, road, W, k, min(10.0, w["line"].length), limit(w["tags"]), rep)
    # where the ramps meet the other roads
    link_nodes = {n for k, w in enumerate(W.w) for n in w["nodes"][1:-1]}
    drive = {n for w in ways if w["tags"].get("highway") in osm.DRIVE and w["tags"]["highway"] not in MAIN + LINK for n in w["nodes"]}
    for k, w in enumerate(W.w):
        if W.main[k] or w["line"].length < 60.0:
            continue
        a, b = w["nodes"][0], w["nodes"][-1]
        if a in drive and a not in link_nodes and not W.last.get(a):
            hit = side_place(road, W, k, 30.0, 1, slide=20.0)
            if hit is not None:
                q, z, t, _ = hit
                g = float(road.ter([q[0]], [q[1]])[0])
                y.pole(q, min(g, z) - 0.3, z + 3.2, r=0.038)
                y.plate(y.picture("autostrada", start_sign()), q, -t, z + 2.6, 1.1, 1.1, off=0.05)
                rep["starts"] += 1
        if b in drive and not W.first.get(b):
            pl = signs_ch.plate("2.02")
            for side in (1, -1):
                hit = side_place(road, W, k, w["line"].length - 22.0, side, slide=20.0)
                if hit is None:
                    continue
                q, z, t, _ = hit
                g = float(road.ter([q[0]], [q[1]])[0])
                y.pole(q, min(g, z) - 0.3, z + 2.1 + pl.h, r=0.032)
                y.plate(y.picture("no_entry", pl.img), q, t, z + 2.1 + pl.h / 2, pl.w, pl.h, off=0.05)
                rep["no_entry"] += 1
    # delineators and SOS posts along the main carriageways
    for k, w in enumerate(W.w):
        if not W.main[k] or W.tunnel[k]:
            continue
        for s in np.arange(DELINEATOR / 2, w["line"].length, DELINEATOR):
            p, t = W.at(k, s)
            e = road.across(p, t)
            if e is None:
                continue
            r = tangent_right(t)
            for off in (e[1] + 0.95, e[0] - 0.95):
                q = p + r * off
                if not road.free(q, e[2], 0.25):
                    continue
                z0 = min(float(road.ter([q[0]], [q[1]])[0]), e[2]) - 0.3
                y.beam(q - r * 0.06, q + r * 0.06, z0, e[2] + 1.05, 0.07, "mp_mw_white")
                y.beam(q - r * 0.063, q + r * 0.063, e[2] + 0.72, e[2] + 0.95, 0.076, "mp_mw_black")
                c = q - t * 0.042                            # seen by the traffic that comes
                y.beam(c - r * 0.025, c + r * 0.025, e[2] + 0.75, e[2] + 0.92, 0.012, "mp_mw_reflector")
                rep["delineators"] += 1
        run = w["line"].length
        first = SOS / 2 if run > SOS / 2 else run / 2 if run > 500 else None
        for s in np.arange(first, run, SOS) if first else ():
            hit = side_place(road, W, k, s, 1, slide=60.0)
            if hit is None:
                continue
            q, z, t, _ = hit
            r = tangent_right(t)
            g = min(float(road.ter([q[0]], [q[1]])[0]), z)
            y.beam(q - r * 0.17, q + r * 0.17, g - 0.3, z + 1.75, 0.3, "mp_mw_orange")
            y.pole(q, z + 1.7, z + 2.9, r=0.03)
            m = y.picture("sos", sos_sign())
            for way in (1, -1):
                y.plate(m, q, t * way, z + 2.6, 0.6, 0.6, off=0.04)
            rep["sos"] += 1
    return rep


def _pt(p):
    import shapely
    return shapely.Point(p)


def motorway_step(root, report=None):
    import signs_net
    from markings_net import read_items, shape_tris, up_faces, CARRIAGE_MATS
    t0 = time.time()
    ways, nodes = osm.load()
    if not any(w["tags"].get("highway") in MAIN + LINK for w in ways):
        print("motorway: none here", flush=True)
        return {}
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    lines = [w["xy"] for w in ways if w["tags"].get("highway") in MAIN + LINK]
    from scipy.spatial import cKDTree
    pts = np.concatenate([np.column_stack([np.interp(np.arange(0, d[-1], 10.0), d, P[:, c]) for c in (0, 1)]) for P in lines
                          for d in [np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]]])
    tree = cKDTree(pts)
    surf = shape_tris(zi, lv, read_items(zi, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"))
    tops = np.concatenate([up_faces(t) for m, t in surf.items() if m in CARRIAGE_MATS or m.startswith("mp_hard_")])
    d, _ = tree.query(tops.mean(1)[:, :2], distance_upper_bound=60.0)
    y = Yard()
    road = Road(tops[np.isfinite(d)], signs_net.Terrain(zi))
    rep = build(ways, nodes, road, y)
    y.mats.update({
        "mp_mw_steel": bng.material("mp_mw_steel", base_color=[0.55, 0.57, 0.58, 1], roughness=0.5, metallic=0.6, ground_type="METAL"),
        "mp_mw_white": bng.material("mp_mw_white", base_color=[0.9, 0.9, 0.88, 1], roughness=0.5),
        "mp_mw_black": bng.material("mp_mw_black", base_color=[0.03, 0.03, 0.03, 1], roughness=0.6),
        "mp_mw_orange": bng.material("mp_mw_orange", base_color=[0.85, 0.28, 0.04, 1], roughness=0.45, ground_type="METAL"),
        "mp_mw_reflector": bng.material("mp_mw_reflector", base_color=[0.95, 0.95, 0.92, 1], roughness=0.1,
                                        detail={"emissiveFactor": [0.18, 0.18, 0.17]})})
    files = y.files
    rel = "art/shapes/signs/motorway/motorway_signs.dae"
    g_items = f"{lv}/main/MissionGroup/props/motorway/items.level.json"
    if not y.mb.empty():
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, "d.dae")
            y.mb.write_dae(f, name="motorway_signs")
            files[f"{lv}/{rel}"] = open(f, "rb").read()
        obj = bng.tsstatic(f"{L}/{rel}", (0, 0, 0), collision=True)
        obj["__parent"] = "motorway"
        files[g_items] = (json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8")
    files[f"{DIR}/motorway.materials.json"] = json.dumps(y.mats, indent=1).encode("utf-8")
    p_items = f"{lv}/main/MissionGroup/props/items.level.json"
    rows = read_items(zi, p_items) if p_items in zi.NameToInfo else []
    if not any(r.get("name") == "motorway" and r.get("class") == "SimGroup" for r in rows):
        rows.append({"name": "motorway", "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    files[p_items] = ("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for i in zi.infolist():
            if i.filename in files or i.filename.startswith(DIR + "/"):
                continue
            zo.keep(i)
        for n, data in sorted(files.items()):
            zo.writestr(n, data)
    rep["triangles"] = y.mb.triangle_count()
    rep["seconds"] = round(time.time() - t0)
    print("motorway:", rep, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep
