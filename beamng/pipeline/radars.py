"""Speed cameras ("radar") at a few single places of the level, with Swiss fines (v3.2).

michi (2026-12-17): fixed radars on real roads that look like the grey Swiss boxes on the pavement; when one catches
you, a camera shutter is heard, a light flash goes off and a small pop-up shows a photo of the car with the fine and,
where the Swiss law asks for it, the (simulated) prison sentence.

The places: dati/radars.json lists the villages where the Polizia cantonale checks speed most weeks (the police do not
publish where the boxes stand), each with an anchor point, the speed limit and the Swiss zone (inside a village,
outside, motorway). For each site the step looks, within `reach` m of the anchor, for the main road (the highest
drivability there) with that limit, on a straight stretch (STRAIGHT_DEG over +-STRAIGHT_M m), and puts the box on the
right-hand edge of the carriageway for one direction of travel (the mp_road_* faces end there, as for the bus shelters),
BOX_GAP m out, square to the road with its camera window turned towards the traffic that comes (TOE degrees into the
road). Not on the carriageway, an AI lane of another road, a building, a wall, a lamp or a bench, a parked car's spot,
nor on ground steeper than MAX_TILT or more than MAX_DZ m away from the road's height. Sites closer than MIN_APART m
to one placed before are skipped.

What it writes (all in the level, read by the game's Lua lua/ge/extensions/magliaso/radar.lua):
- art/shapes/props/radars/radar_box.dae + radars.materials.json: the box (one shape for all sites);
- MissionGroup/props/radars: per site a TSStatic named radar_<id> (it collides: a car that hits it stops) and a
  SpotLight radar_flash_<id> at the window, aimed down the road, off (the Lua turns it on for FLASH_S);
- radars.json at the level's root: sites (box, gate, direction, lane, limit, zone) and the law (dati/radar_law.json);
- art/sound/radar_shutter.wav: the shutter, made here (shutter_wav: clicks and the curtain's whir from numbers; no
  recording, so no licence to credit);
- beside levels/ (as the races' missions): lua/ge/extensions/magliaso/radar.lua and scripts/magliaso_radar/modScript.lua
  (copied from beamng/mod), which load the extension when the mod is on; it does nothing on other levels.

A finishing step of build_level.py (FINISH), on the built level; alone: python build_level.py --finish radars
Idempotent: a rerun replaces its own group, files and Lua.
"""
import json, math, os, shutil, time, wave, zipfile
import numpy as np
import shapely
from scipy.spatial import cKDTree
import bng
from area import here
import parking
from config import LEVEL_NAME, ZONE
from markings_net import read_items, shape_tris, up_faces
from road_mesh import TriSurface

HERE = os.path.dirname(os.path.abspath(__file__))
DATI = os.path.join(os.path.dirname(HERE), "dati")
MOD = os.path.join(os.path.dirname(HERE), "mod")
D = "art/shapes/props/radars"
GROUP = "radars"
SOUND = "art/sound/radar_shutter.wav"
ROAD_MAT = "mp_road_"            # the carriageway's materials
STRAIGHT_M, STRAIGHT_DEG = 35.0, 7.0
BOX_GAP = 0.45                   # m from the edge of the asphalt to the box's road side
BOX_W, BOX_D = 0.62, 0.44        # m: the cabinet along the road (x) and across it (y)
TOE = 12.0                       # degrees the window turns from straight down the road into it
GATE_BACK = 12.0                 # m before the box where the speed is measured (the car is photographed there)
LANE_OUT = 1.0                   # m beyond the half width the gate still takes a car (driving on the edge)
MAX_TILT = 0.15
MAX_DZ = 0.6                     # m between the box's ground and the road edge's height
LANE_CLEAR = 0.3
MIN_APART = 150.0
VERGE_CLEAR = 3.0               # m from every wall and building for a box on the verge
MIN_DRIVE = 0.75                 # drivability of the roads a radar may stand on
SKIP_ROADS = ("strada_cantonale",)   # the hillclimb route (races.py): no radar in a time trial
FLASH_FWD = 0.30                 # m from the box's centre to the window (along its facing)
FLASH_Z = 2.05                   # m over the ground


def _box(mb, mat, x0, x1, y0, y1, z0, z1, top_front=None, faces="all", col=None):
    """An axis-aligned box (local frame), its faces out; top_front: z of the top at y1 (a sloping lid)."""
    zf = z1 if top_front is None else top_front
    c = {(0, 0): (x0, y0, z1), (1, 0): (x1, y0, z1), (0, 1): (x0, y1, zf), (1, 1): (x1, y1, zf)}
    P = np.array
    quads = {
        "top": [P(c[(0, 0)]), P(c[(1, 0)]), P(c[(1, 1)]), P(c[(0, 1)])],
        "front": [P((x0, y1, z0)), P((x0, y1, zf)), P((x1, y1, zf)), P((x1, y1, z0))],
        "back": [P((x1, y0, z0)), P((x1, y0, z1)), P((x0, y0, z1)), P((x0, y0, z0))],
        "left": [P((x0, y0, z0)), P((x0, y0, z1)), P((x0, y1, zf)), P((x0, y1, z0))],
        "right": [P((x1, y1, z0)), P((x1, y1, zf)), P((x1, y0, z1)), P((x1, y0, z0))],
    }
    for k, q in quads.items():
        if faces != "all" and k not in faces:
            continue
        a, b, cc, d = q
        V = np.array([a, b, cc, a, cc, d])
        n = np.cross(b - a, cc - a)
        n = n / (np.linalg.norm(n) + 1e-12)
        uv = np.column_stack([V[:, 0] + V[:, 1], V[:, 2]]) / 0.5
        mb.add(mat, V, uvs=uv, normals=np.tile(n, (6, 1)), colors=col)


def box_mesh():
    """The Swiss roadside radar of michi's photo (local frame: +y = where the camera looks, x along the road, z up,
    origin at the middle of its foot): a grey cabinet 1.32 m high, on it a narrower column with a dark camera window
    and a lid sloping down to the back (2.42 m at the front), a door with a dark handle, a slot on the cabinet."""
    mb = bng.MeshBuilder()
    w, d = BOX_W / 2, BOX_D / 2
    _box(mb, "mp_radar_body", -w, w, -d, d, 0.0, 1.32)                       # cabinet
    _box(mb, "mp_radar_body", -w - 0.01, w + 0.01, -d - 0.01, d + 0.01, 1.30, 1.36)  # its lid's rim
    _box(mb, "mp_radar_body", -0.22, 0.22, -0.18, 0.17, 1.36, 2.36, top_front=2.42)  # column
    # the window over the camera and the flash (a dark plate a little proud of the column's front)
    _box(mb, "mp_radar_glass", -0.18, 0.18, 0.17, 0.185, 1.86, 2.34, faces=("front", "left", "right", "top"))
    _box(mb, "mp_radar_glass", -0.07, 0.07, 0.185, 0.195, 2.06, 2.20, faces=("front", "left", "right", "top"))  # lens
    _box(mb, "mp_radar_seam", -0.17, 0.17, 0.17, 0.176, 1.40, 1.82, faces=("front",))   # the door's seam
    _box(mb, "mp_radar_body", -0.16, 0.16, 0.172, 0.18, 1.41, 1.81, faces=("front", "left", "right", "top"))  # door
    _box(mb, "mp_radar_dark", -0.135, -0.11, 0.18, 0.20, 1.52, 1.68)          # its handle
    _box(mb, "mp_radar_dark", -0.12, 0.12, d, d + 0.025, 1.12, 1.16)          # slot on the cabinet's front
    _box(mb, "mp_radar_dark", w, w + 0.02, -0.06, 0.06, 0.38, 0.60)           # side lock
    _box(mb, "mp_radar_dark", -w - 0.01, w + 0.01, -d - 0.01, d + 0.01, 0.0, 0.05)    # plinth
    return mb


def materials():
    return [bng.material("mp_radar_body", base_color=[0.70, 0.71, 0.72, 1.0], roughness=0.45, metallic=0.15),
            bng.material("mp_radar_glass", base_color=[0.03, 0.035, 0.04, 1.0], roughness=0.08, metallic=0.3),
            bng.material("mp_radar_seam", base_color=[0.30, 0.31, 0.32, 1.0], roughness=0.6),
            bng.material("mp_radar_dark", base_color=[0.10, 0.10, 0.11, 1.0], roughness=0.55)]


def shutter_wav(rate=44100, seed=17):
    """A camera shutter (16-bit mono WAV bytes): the mirror's click, the curtain's short whir, the second click and a
    soft wind-on, about 0.45 s. Made from numbers here, so the sound is the level's own."""
    rng = np.random.default_rng(seed)
    n = int(0.48 * rate)
    t = np.arange(n) / rate
    y = np.zeros(n)

    def click(at, f, amp, decay):
        k = t >= at
        tt = t[k] - at
        burst = rng.standard_normal(k.sum()) * np.exp(-tt / 0.0012)
        ring = np.sin(2 * np.pi * f * tt) * np.exp(-tt / decay) + 0.5 * np.sin(2 * np.pi * f * 2.13 * tt) * np.exp(-tt / (decay * 0.6))
        y[k] += amp * (0.8 * burst + ring)

    click(0.010, 2900.0, 0.85, 0.012)
    click(0.016, 1300.0, 0.35, 0.020)
    k = (t > 0.03) & (t < 0.11)                         # the curtain
    whir = rng.standard_normal(k.sum())
    whir = np.convolve(whir, np.ones(6) / 6, mode="same") * np.sin(np.pi * (t[k] - 0.03) / 0.08) ** 2
    y[k] += 0.18 * whir
    click(0.105, 3400.0, 1.0, 0.010)
    click(0.112, 1700.0, 0.40, 0.018)
    k = (t > 0.18) & (t < 0.42)                         # the wind-on motor, low and short
    tt = t[k] - 0.18
    motor = (np.sin(2 * np.pi * 180 * tt) + 0.4 * np.sign(np.sin(2 * np.pi * 360 * tt))) * np.sin(np.pi * tt / 0.24) ** 2
    y[k] += 0.10 * motor + 0.04 * rng.standard_normal(k.sum()) * np.sin(np.pi * tt / 0.24) ** 2
    y = y / np.max(np.abs(y)) * 0.9
    pcm = (y * 32767).astype("<i2").tobytes()
    import io
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


class Axes:
    """The AI roads every metre: points, tangents, half widths, heights, road index, distance along the road."""

    def __init__(self, roads):
        P, T, H, Z, R, S = [], [], [], [], [], []
        for k, road in enumerate(roads):
            nd = np.asarray(road.get("nodes", []), np.float64)
            if len(nd) < 2:
                continue
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(nd[:, :2], axis=0).T))]
            if s[-1] < 1.0:
                continue
            sd = np.linspace(0, s[-1], max(int(s[-1]), 1) + 1)
            p = np.column_stack([np.interp(sd, s, nd[:, 0]), np.interp(sd, s, nd[:, 1])])
            tg = np.gradient(p, axis=0)
            tg /= np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
            P.append(p); T.append(tg); S.append(sd)
            H.append(np.interp(sd, s, nd[:, 3]) / 2 if nd.shape[1] > 3 else np.full(len(sd), 2.5))
            Z.append(np.interp(sd, s, nd[:, 2]))
            R.append(np.full(len(sd), k))
        self.P, self.T, self.H = np.concatenate(P), np.concatenate(T), np.concatenate(H)
        self.Z, self.R, self.S = np.concatenate(Z), np.concatenate(R), np.concatenate(S)
        self.tree = cKDTree(self.P)

    def straight(self, i):
        """True when the road of point i runs straight STRAIGHT_M m either side of it."""
        r = self.R[i]
        idx = np.flatnonzero(self.R == r)
        s0 = self.S[i]
        a = idx[np.argmin(np.abs(self.S[idx] - (s0 - STRAIGHT_M)))]
        b = idx[np.argmin(np.abs(self.S[idx] - (s0 + STRAIGHT_M)))]
        if self.S[b] - self.S[a] < 2 * STRAIGHT_M - 2:
            return False
        seg = idx[(self.S[idx] >= self.S[a]) & (self.S[idx] <= self.S[b])]
        ang = np.degrees(np.arccos(np.clip(self.T[seg] @ self.T[i], -1, 1)))
        return bool(ang.max() < STRAIGHT_DEG)


def frame(f):
    """rotationMatrix whose local +y is the horizontal direction f (x = y x z)."""
    return bng.rot_local_x_to(math.atan2(-f[0], f[1]))


def place_site(site, roads, ax, carr, ground, obst, props, spots, placed, side=None, level=2):
    """The box, gate and direction for one site, or (None, reason). side: the pavements' top faces (a box stands on
    a pavement where there is one: Ground reads roads/surfaces only, and since v3.1 the raised pavements are in
    roads/sidewalks); level: 2 only on a pavement, 1 also on other paved ground (a yard's edge), 0 also on the verge."""
    anchor = np.asarray(site["anchor"], float)
    near = ax.tree.query_ball_point(anchor, float(site.get("reach", 250)))
    if not near:
        return None, "no road"
    if site["limit"] is None:                      # an OpenStreetMap camera without a limit: that of the main road there
        main = max(near, key=lambda i: (round(float(roads[ax.R[i]].get("drivability", 0)), 2), -np.hypot(*(ax.P[i] - anchor))))
        site["limit"] = round(float(roads[ax.R[main]].get("speedLimit", 50 / 3.6)) * 3.6)
    lim = float(site["limit"])
    site.setdefault("zone", "localita" if lim <= 50 else "autostrada" if lim >= 100 else "fuori")
    near = np.asarray(near)
    ok = np.array([round(float(roads[ax.R[i]].get("speedLimit", 0)) * 3.6) == lim
                   and float(roads[ax.R[i]].get("drivability", 0)) >= MIN_DRIVE
                   and not str(roads[ax.R[i]].get("name", "")).startswith(SKIP_ROADS) for i in near])
    near = near[ok]
    if not len(near):
        return None, f"no road of {lim:.0f} km/h"
    drive = np.array([float(roads[ax.R[i]].get("drivability", 0)) for i in near])
    dist = np.hypot(*(ax.P[near] - anchor).T)
    order = near[np.lexsort((dist, -np.round(drive, 2)))]
    tried = 0
    for i in order[::3]:                                   # every 3 m along the candidates, the best first
        if any(np.hypot(*(ax.P[i] - q)) < MIN_APART for q in placed):
            continue
        if not ax.straight(i):
            continue
        tried += 1
        if tried > 400:
            break
        road = roads[ax.R[i]]
        dirs = (1, -1) if not road.get("oneWay") else (1,)
        for sg in dirs:
            d = ax.T[i] * sg                               # the measured traffic drives along d
            r = np.array([d[1], -d[0]])                    # its right
            off = np.arange(0.0, 9.0, 0.25)
            z = carr.height(ax.P[i][0] + r[0] * off, ax.P[i][1] + r[1] * off, "near",
                            zhint=np.full(len(off), ax.Z[i]))
            if np.isfinite(z).all() or not np.isfinite(z[0]):
                continue                                   # carriageway all the way (a junction) or none at all
            edge = max(float(ax.H[i]), float(off[np.argmin(np.isfinite(z))]))
            c = ax.P[i] + r * (edge + BOX_GAP + BOX_D / 2)
            f = -d * math.cos(math.radians(TOE)) - r * math.sin(math.radians(TOE))
            f = f / np.hypot(*f)
            x = np.array([f[1], -f[0]])
            corners = np.array([c + x * sx * BOX_W / 2 + f * sy * BOX_D / 2 for sx in (-1, 1) for sy in (-1, 1)])
            fp = shapely.Polygon(corners[[0, 1, 3, 2]])
            G = np.concatenate([corners, [c]])
            zr = carr.height(G[:, 0], G[:, 1], "near", zhint=np.full(len(G), ax.Z[i]))
            if np.isfinite(zr).any():
                continue                                   # on the carriageway
            lane = ax.tree.query_ball_point(c, 12.0)
            lane = [j for j in lane if ax.R[j] != ax.R[i] or abs(ax.S[j] - ax.S[i]) > 30]
            if lane and (shapely.distance(fp, shapely.points(ax.P[lane])) < ax.H[lane] + LANE_CLEAR).any():
                continue                                   # in another road's lane
            if obst is not None and len(obst.query_ball_point(c, 0.9 if level else VERGE_CLEAR)):
                continue                                   # a building or a wall (on the verge: no gap in a wall,
                                                           # which is a gate or a drive)
            if props is not None and len(props.query_ball_point(c, 1.2)):
                continue                                   # a lamp, a bench, a bin
            if spots is not None and len(spots.query(fp.buffer(0.3), predicate="intersects")):
                continue
            zs = side.height(G[:, 0], G[:, 1], "near", zhint=np.full(len(G), ax.Z[i])) if side is not None else np.full(len(G), np.nan)
            zp = ground.paved(G[:, 0], G[:, 1])
            zg = np.where(np.isfinite(zs), zs, np.where(np.isfinite(zp), zp, ground.terrain(G[:, 0], G[:, 1])))
            if level == 2 and not np.isfinite(zs).all():
                continue                                   # the first pass: a box on a pavement, as in the photo
            if level == 1 and not (np.isfinite(zs) | np.isfinite(zp)).all():
                continue
            if (zg.max() - zg.min()) / BOX_W > MAX_TILT or abs(float(zg.min()) - ax.Z[i]) > MAX_DZ + 0.3:
                continue
            gi = ax.tree.query(ax.P[i] - d * GATE_BACK)[1]
            zb = float(zg.min())
            return {"id": site["id"], "village": site["village"], "limit": int(lim), "zone": site.get("zone", "localita"),
                    "road": road.get("name", ""), "box": [round(float(c[0]), 3), round(float(c[1]), 3), round(zb, 3)],
                    "facing": [round(float(f[0]), 4), round(float(f[1]), 4)],
                    "dir": [round(float(d[0]), 4), round(float(d[1]), 4)],
                    "gate": [round(float(ax.P[gi][0]), 3), round(float(ax.P[gi][1]), 3), round(float(ax.Z[gi]), 3)],
                    "axis": [round(float(ax.P[i][0]), 3), round(float(ax.P[i][1]), 3), round(float(ax.Z[i]), 3)],
                    "lane": [-0.5, round(float(ax.H[i]) + LANE_OUT, 2)],
                    "half_width": round(float(ax.H[i]), 2), "edge_m": round(edge, 2)}, None
    return None, "no room"


def radars_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    sites = json.load(open(os.path.join(DATI, "radars.json"), encoding="utf-8"))["sites"]
    if ZONE:                                       # the hand-checked cameras in this zone, then OpenStreetMap's others
        import zone_data
        sites = [s for s in sites if here(*s["anchor"][:2])]
        sites += [s for s in zone_data.radars()
                  if all(np.hypot(s["anchor"][0] - q["anchor"][0], s["anchor"][1] - q["anchor"][1]) > 60.0 for q in sites)]
        if not sites:
            print("radars: no speed camera in the zone, nothing done", flush=True)
            return {"sites": 0}
    law = json.load(open(os.path.join(DATI, "radar_law.json"), encoding="utf-8"))
    roads = [r for r in read_items(zi, f"{lv}/main/MissionGroup/AIRoads/items.level.json")
             if r.get("class") == "DecalRoad" and len(r.get("nodes", [])) > 1]
    ax = Axes(roads)
    surf = shape_tris(zi, lv, read_items(zi, f"{lv}/main/MissionGroup/roads/surfaces/items.level.json"))
    carr = TriSurface(np.concatenate([up_faces(t) for m, t in surf.items() if m.startswith(ROAD_MAT)]))
    del surf
    ground = parking.Ground(zi, lv)
    anchors = np.array([s["anchor"] for s in sites], float)
    otree, _ = parking.obstacles(zi, lv, anchors, max(float(s.get("reach", 250)) for s in sites) + 20)
    pp = []
    for g in parking.PROP_GROUPS + ("bus_shelters", "shopfronts", "street_lights"):
        f = f"{lv}/main/MissionGroup/props/{g}/items.level.json"
        if f in zi.NameToInfo:
            pp += [o["position"][:2] for o in read_items(zi, f) if "position" in o and o.get("class") == "TSStatic"]
    ptree = cKDTree(np.asarray(pp, float)) if pp else None
    polys = []
    for nm in (f"{lv}/city.sites.json", f"{lv}/facilities.sites.json"):
        if nm in zi.NameToInfo:
            for sp in json.loads(zi.read(nm)).get("parkingSpots", []):
                qx, qy, qz, qw = sp.get("rot", [0, 0, 0, 1])
                yaw = 2 * math.atan2(qz, qw)
                w, l = sp.get("scl", [2.5, 5.0, 3])[:2]
                c, s_ = math.cos(yaw), math.sin(yaw)
                polys.append(shapely.Polygon([(sp["pos"][0] + u * c - v * s_, sp["pos"][1] + u * s_ + v * c)
                                              for u, v in ((-w / 2, -l / 2), (w / 2, -l / 2), (w / 2, l / 2), (-w / 2, l / 2))]))
    spots = shapely.STRtree(polys) if polys else None

    side = None
    sw = f"{lv}/main/MissionGroup/roads/sidewalks/items.level.json"
    if sw in zi.NameToInfo:
        st = shape_tris(zi, lv, read_items(zi, sw))
        ups = [up_faces(t) for m, t in st.items() if "kerb" not in m]
        if ups:
            side = TriSurface(np.concatenate(ups))
    out, rep, placed = [], {"sites": len(sites), "placed": 0, "left_out": {}, "on": {}}, []
    for site in sites:
        for level in (2, 1, 0):
            res, why = place_site(site, roads, ax, carr, ground, otree, ptree, spots, placed, side, level)
            if res is not None:
                rep["on"][site["id"]] = ("pavement", "paved", "verge")[2 - level]
                break
        if res is None:
            rep["left_out"][site["id"]] = why
            continue
        placed.append(np.asarray(res["box"][:2]))
        out.append(res)
    rep["placed"] = len(out)
    rep["radars"] = [{k: r[k] for k in ("id", "road", "limit", "box", "edge_m")} for r in out]

    files = {}
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "radar_box.dae")
        box_mesh().write_dae(p, name="radar_box", origin=(0, 0, 0), detail=2)
        files[f"{lv}/{D}/radar_box.dae"] = open(p, "rb").read()
    files[f"{lv}/{D}/radars.materials.json"] = json.dumps({m["name"]: m for m in materials()}, indent=1).encode("utf-8")
    files[f"{lv}/{SOUND}"] = shutter_wav()
    objs = []
    for r in out:
        f = np.r_[r["facing"], 0.0]
        rot = frame(f)
        ob = bng.tsstatic(f"/levels/{LEVEL_NAME}/{D}/radar_box.dae", r["box"], rot=rot, collision=True,
                          name=f"radar_{r['id']}")
        ob["__parent"] = GROUP
        objs.append(ob)
        lp = np.asarray(r["box"]) + np.r_[f[:2] * FLASH_FWD, FLASH_Z]
        objs.append({"class": "SpotLight", "name": f"radar_flash_{r['id']}", "persistentId": bng.pid(),
                     "__parent": GROUP, "position": [round(float(v), 3) for v in lp], "rotationMatrix": rot,
                     "range": 35.0, "innerAngle": 40.0, "outerAngle": 80.0, "brightness": 6.0,
                     "color": [1.0, 0.97, 0.92, 1.0], "castShadows": False, "isEnabled": False})
        r["flash"] = [round(float(v), 3) for v in lp]
    files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n").encode("utf-8")
    p_items = f"{lv}/main/MissionGroup/props/items.level.json"
    rows = read_items(zi, p_items)
    if not any(r.get("name") == GROUP and r.get("class") == "SimGroup" for r in rows):
        rows.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    files[p_items] = ("\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n").encode("utf-8")
    cfg = {"version": 1, "level": LEVEL_NAME, "sound": f"levels/{LEVEL_NAME}/{SOUND}",
           "gate_back_m": GATE_BACK, "sites": out, "law": law}
    files[f"{lv}/radars.json"] = json.dumps(cfg, indent=1, ensure_ascii=False).encode("utf-8")

    now = time.localtime()[:6]
    with zi.writer() as zo:
        for i in zi.infolist():
            if i.filename not in files:
                zo.keep(i)
        for nm, data in sorted(files.items()):
            zo.writestr(zipfile.ZipInfo(nm, now), data, compress_type=zipfile.ZIP_DEFLATED)
    # the game's Lua, beside levels/ (package.py zips lua/ and scripts/ with the level)
    # v3.5: the time trial recorder of the leaderboards (tempi.lua) travels with the radar's Lua
    for rel in ("lua/ge/extensions/magliaso/radar.lua", "scripts/magliaso_radar/modScript.lua",
                "lua/ge/extensions/magliaso/tempi.lua", "scripts/magliaso_tempi/modScript.lua",
                # no burst tyres on our maps (issue #15)
                "lua/ge/extensions/magliaso/gomme.lua", "lua/vehicle/extensions/magliaso/gomme.lua",
                "scripts/magliaso_gomme/modScript.lua",
                # the traffic's cars looked after (stuck ones, respawns, overtaking)
                "lua/ge/extensions/magliaso/traffico.lua", "lua/ge/extensions/magliaso/THIRD_PARTY_traffico.txt",
                "lua/vehicle/extensions/magliaso/ruote.lua", "scripts/magliaso_traffico/modScript.lua"):
        dst = os.path.join(root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(MOD, rel), dst)
    rep["seconds"] = round(time.time() - t0)
    print("radars:", rep, flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(rep, open(report, "w"), indent=1)
    return rep
