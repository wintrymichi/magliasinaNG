"""The sights of the Ticino level: a spawn point at every place made by hand, the same places on the M map, the drive that
joins some of them (michi, 2026-12-28: a player "drove round the whole map" and found none of them).

SPOTS and TOUR are the tables. The level starts at DEFAULT.

make     looks for a free lane at every place (spawns.check: on the asphalt, nothing in the car's box), the car facing the
         sight where the road allows it, and works the drive out over the AI roads; writes both to dati/spots.json. By hand, on a
         base (its ai/roads.json) and the slices of a release (GH_TOKEN), when the tables change:
             python spots.py make <levels/ticino of a base> <release tag> [id ...]
install  (region_base.py) checks every frozen place again on the roads and collision cells of the base being built, moves the
         ones that do not pass any more, and returns the spawn points. A place with no free lane is left out, with a WARNING.
The drive is no race: no clock, no checkpoints, nothing under gameplay/missions. The M map draws it, the minimap shows it
while it is on (worldmap.lua).
"""
import json
import math
import os
import shutil
import sys

import numpy as np

import spawns

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.join(HERE, "dati", "spots.json")
PICTURES = os.path.join(HERE, "dati", "spots")           # <id>.jpg: the selector's and the M map's picture (spots_pictures.py)
PREFIX = "spot_"
DEFAULT = "lugano_lungolago"
RADIUS = 90.0                  # m round `near` in which a lane is looked for
AWAY_M = 60.0                  # facing away from the sight costs as much as standing this much farther from `near`
MIN_DRIVE = 0.8
CROSS_DRIVE = 0.5              # the footpath of a lake front beside the road is no junction

# id, name, near: where the car should stand, look: what it should see (local metres), one line for the card; options:
# r (m), drive (the least drivability: squares and village lanes 0.5, tracks 0.1)
SPOTS = [
    ("lugano_lungolago", "Lugano, lake front", (6353, 1375), (6800, 1660),
     "The promenade with the lake on one side and the arcades and the Casino on the other.", {"r": 60}),
    ("lugano_lac", "Lugano, LAC", (6210, 1080), (6170, 960), "The green arts centre and the old Hotel Palace.", {}),
    ("lugano_terminale", "Lugano, bus terminal", (6400, 1735), (6368, 1743), "Mario Botta's glass roof and the houses round it.", {}),
    ("lugano_cornaredo", "Lugano, Cornaredo", (7237, 3825), (7200, 3700), "The new arena, the ice rink and the cinema.", {}),
    ("paradiso", "Paradiso", (5990, 270), (6034, 141), "The lake front below Monte San Salvatore and its funicular.", {}),
    ("gandria", "Gandria", (10527, 1911), (10355, 1776), "The village of steps on the lake, seen from the road.", {}),
    ("melide", "Melide, Swissminiatur", (6484, -4067), (6406, -4124), "Switzerland at 1:25, beside the causeway.", {}),
    ("morcote", "Morcote", (3655, -7639), (3760, -7600), "The arcades on the water, Santa Maria del Sasso above.", {}),
    ("riva_san_vitale", "Riva San Vitale", (8082, -9447), (8050, -9450), "The oldest baptistery in Switzerland.", {}),
    ("mendrisio", "Mendrisio, old town", (9609, -13301), (9582, -13255), "The church on its hill and the old Corso.", {}),
    ("foxtown", "Mendrisio, outlet", (8691, -12829), (8825, -12809), "The outlet centre with the casino at the motorway exit.", {}),
    ("serfontana", "Morbio, Serfontana", (11789, -16046), (11783, -16150), "The shopping centre with its tower.", {"r": 150}),
    ("chiasso", "Chiasso, Corso and customs", (13134, -17450), (13160, -17478), "The last street before Italy.", {"r": 40}),
    ("agno_aeroporto", "Agno, airport", (3030, 1440), (2978, 1388), "Lugano's airport: terminal, tower, hangars.",
     {"r": 260, "drive": 0.5}),
    ("manno", "Manno", (4143, 4774), (4000, 4800), "The main road and the old core.", {"r": 250}),
    ("rivera", "Rivera, Splash", (3713, 15088), (3773, 15030), "The water park and the gondola up Monte Tamaro.", {}),
    ("cadenazzo", "Cadenazzo, traffic lights", (5263, 17941), (5320, 17930), "The new traffic lights of autumn 2026.", {}),
    ("bellinzona_castelgrande", "Bellinzona, Castelgrande", (11190, 22667), (11330, 22600), "The castle on the rock in the middle of town.", {"r": 60}),
    ("bellinzona_collegiata", "Bellinzona, Collegiata", (11478, 22424), (11530, 22462), "The square under the castle walls.",
     {"r": 40, "drive": 0.5}),
    ("montebello", "Bellinzona, Montebello", (11910, 22424), (11780, 22405), "The second castle, on the slope.", {"r": 60}),
    ("sasso_corbaro", "Bellinzona, Sasso Corbaro", (12090, 22095), (12030, 22080), "The highest of the three castles.",
     {"r": 50, "drive": 0.5}),
    ("locarno", "Locarno, Piazza Grande", (-6005, 19676), (-6090, 19630), "Arcades and river cobbles: the square of the film festival.",
     {"r": 40, "drive": 0.5}),
    ("locarno_castello", "Locarno, Castello Visconteo", (-6187, 19429), (-6209, 19478), "The castle with its court and loggia.", {}),
    ("madonna_del_sasso", "Orselina, Madonna del Sasso", (-6286, 20352), (-6222, 20306), "The sanctuary on the rock over Locarno.", {"r": 150}),
    ("ascona", "Ascona", (-7884, 17727), (-7990, 17830), "The lake front with its cafes.", {"r": 120}),
    ("verzasca", "Verzasca dam", (-1850, 22639), (-2002, 22730), "220 m of concrete, the jump of GoldenEye. You can drive over the crest.",
     {"r": 60}),
    ("corippo", "Corippo", (-2654, 27157), (-2640, 27092), "Stone houses on a slope: once the smallest commune in Switzerland.", {"r": 250, "drive": 0.5}),
    ("lavertezzo", "Lavertezzo", (-2806, 29533), (-2965, 29640), "The Ponte dei Salti over the green pools.", {}),
    ("sonogno", "Sonogno", (-7061, 39736), (-7136, 39756), "The last village of the Verzasca valley.", {"r": 350, "drive": 0.5}),
    ("foroglio", "Foroglio", (-25440, 41995), (-25600, 42060), "Rustici under a waterfall of 110 m.", {"r": 200}),
    ("bosco_gurin", "Bosco Gurin", (-29771, 35743), (-29746, 35700), "The highest village in Ticino, founded by the Walser.",
     {"r": 250, "drive": 0.5}),
    ("mogno", "Mogno", (-16675, 48536), (-16692, 48506), "Mario Botta's striped church.", {"r": 30, "drive": 0.5}),
    ("biasca", "Biasca", (7161, 41050), (7199, 41085), "The centre, and San Pietro e Paolo above it.", {}),
    ("giornico", "Giornico", (-359, 45655), (-400, 45600), "Two stone bridges, an island and San Nicolao.", {"r": 120}),
    ("faido", "Faido", (-6292, 54004), (-6200, 54010), "The old hotels of the Gotthard road.", {}),
    ("ambri", "Ambrì, Gottardo Arena", (-14230, 57647), (-14289, 57708), "The arena, and the old runway to drive on.", {"r": 150}),
    ("airolo", "Airolo", (-21047, 59234), (-21102, 59255), "The village at the foot of the Tremola.", {}),
    ("gottardo", "Gotthard pass", (-24325, 62275), (-24269, 62267), "The hospice and the small lakes at 2,100 m.", {}),
]
# places with no road to them: on the map only, no spawn point
VIEWS = [
    ("san_salvatore", "Monte San Salvatore", (5925, -1570), "The summit over Lugano. No road: the funicular goes up from Paradiso."),
    ("generoso", "Monte Generoso, Fiore di pietra", (11747, -6839), "Mario Botta's stone flower. No road to the summit."),
    ("alpe_foppa", "Monte Tamaro, Alpe Foppa", (1635, 13999), "Mario Botta's church. No road: the gondola goes up from Rivera."),
    ("isole_brissago", "Brissago islands", (-10569, 15504), "The villa and its gardens on the lake. No road."),
]
# the drive: way = waypoints in the traffic's direction; stops = (name, x, y, what is said there)
TOUR = {
    "id": "lakes", "label": "Lugano to Morcote", "start": DEFAULT,
    "text": "A quiet drive along the lake past the sights. No clock.",
    "way": [(6645, 1600), (6545, 1820), (6400, 1800), (6385, 1740), (6415, 1482), (6484, 1452), (6215, 1080), (5960, 480), (6031, 177),
            (6250, 20), (6377, -4006), (6030, -4220), (3655, -7639)],
    "stops": [("Casino and Villa Ciani", 6650, 1510), ("Piazza Indipendenza", 6645, 1660),
              ("Bus terminal by Mario Botta", 6385, 1740), ("LAC", 6212, 1000), ("Paradiso", 5990, 270),
              ("Melide, Swissminiatur", 6366, -4004), ("Morcote", 3655, -7639)],
}


# ------------------------------------------------------------------ a lane for the car
def _ways(road, x, y, z, w, th):
    """The lanes at a point of the road: one on a one-way road, one each way on the others."""
    out = [spawns.lane(road, x, y, z, w, th)]
    if road.get("oneWay") not in (True, 1, "1", "true"):
        out.append(spawns.lane(road, x, y, z, w, th + math.pi))
    return out


def find(R, ground, near, look, r=RADIUS, drive=MIN_DRIVE):
    """(x, y, z of the surface, theta) of the best free lane round `near`, or None: near, and facing `look`."""
    cand = []
    for x, y, z, w, th, ri in R.samples(near[0], near[1], r, drive):
        if spawns._from_end(R, ri, x, y) < spawns.END_M and math.dist(R.roads[ri]["nodes"][0][:2], R.roads[ri]["nodes"][-1][:2]) > 40:
            continue
        for lx, ly, lth in _ways(R.roads[ri], x, y, z, w, th):
            to = math.atan2(look[1] - ly, look[0] - lx)
            cand.append((math.dist((lx, ly), near) + AWAY_M * (1 - math.cos(to - lth)) / 2, lx, ly, z, lth, ri))
    surfaces = spawns.SURFACES if drive >= spawns.OWN_DRIVE else spawns.TRACK_SURFACES
    for _, x, y, z, th, ri in sorted(cand):
        if spawns._junction(R, x, y, ri, CROSS_DRIVE):
            continue
        ok, _, zs = spawns.check(ground, x, y, z, th, surfaces)
        if ok:
            return x, y, zs, th
    return None


def road_z(R, x, y, z):
    """The height of the AI road under a place (a bridge or the road under it: the one nearest z), or None."""
    idx = R.near(x, y, 12.0)
    if not len(idx):
        return None
    d, t = R.closest(x, y, idx)
    zr = R.S[idx, 4] + t * (R.S[idx, 5] - R.S[idx, 4])
    k = np.flatnonzero(d < 8.0)
    return float(zr[k[np.argmin(np.abs(zr[k] - z) + d[k])]]) if len(k) else None


# ------------------------------------------------------------------ the drive
def quiet_time(xy, limit):
    """Seconds of a quiet car along the points xy, one every metre: at the speed limit, slower in the bends (4 m/s2 across),
    2 m/s2 to pick up speed and 3 to brake."""
    d = np.diff(xy, axis=0)
    ds = np.maximum(np.hypot(*d.T), 1e-6)
    k = np.convolve(np.abs(np.gradient(np.unwrap(np.arctan2(d[:, 1], d[:, 0])), np.cumsum(ds))), np.ones(21) / 21, mode="same")
    v = np.minimum(np.sqrt(4 / np.maximum(k, 1e-6)), limit)
    v[0] = 1.0
    for i in range(1, len(v)):
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 4 * ds[i - 1]))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 6 * ds[i]))
    return float((ds / np.maximum(v, 1.0)).sum())


def tour_line(roads, start, tour=TOUR):
    """The drive as [(x, y, z, width)] along the AI roads, its length and the minutes of a quiet car (quiet_time)."""
    import races
    graph = races.Graph(roads)
    L = graph.line([start] + list(tour["way"]))
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L[:, :2], axis=0).T))]
    q = np.arange(0, s[-1], 1.0)
    xy = np.column_stack([np.interp(q, s, L[:, 0]), np.interp(q, s, L[:, 1])])
    lim = np.array([float(r.get("speedLimit") or 13.9) for r in roads])
    return L, float(s[-1]), quiet_time(xy, lim[graph.K[graph.tree.query(xy[1:])[1]]]) / 60


def make(base, tag, only=()):
    import races
    import region_base
    roads = races.read_roads(os.path.join(base, "ai", "roads.json"))
    R = spawns.Roads(roads)
    with open(os.path.join(base, "stream.json"), encoding="utf-8") as f:
        st = json.load(f)
    ground = region_base.slices_ground(region_base.Slices(tag=tag), st["origin"], st["cell"] * st["square"],
                                       st["colGroundTypes"], st["zoneCores"])
    old = {s["id"]: s for s in load()["spots"]} if os.path.exists(FROZEN) else {}
    out = []
    for sid, label, near, look, text, opt in SPOTS:
        s = old.get(sid)
        if not s or not only or sid in only:
            got = find(R, ground, near, look, opt.get("r", RADIUS), opt.get("drive", MIN_DRIVE))
            if got is None:
                print("%-26s NO FREE LANE" % sid, flush=True)
                continue
            x, y, z, th = got
            s = {"id": sid, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "heading": round(th, 4)}
            off = math.degrees(math.atan2(look[1] - y, look[0] - x) - th)
            print("%-26s (%.1f, %.1f, %.1f), %3.0f m from its point, the sight %4.0f deg off the bonnet, %.0f m away" % (
                sid, x, y, z, math.dist((x, y), near), (off + 180) % 360 - 180, math.dist((x, y), look)), flush=True)
        s.update(label=label, text=text, drive=opt.get("drive", MIN_DRIVE))
        out.append(s)
    start = next(s for s in out if s["id"] == TOUR["start"])
    L, length, minutes = tour_line(roads, (start["x"], start["y"]))
    from worldmap import _rdp
    tour = {k: TOUR[k] for k in ("id", "label", "text")}
    tour.update(start=TOUR["start"], length_m=round(length), minutes=round(minutes, 1),
                line=[[round(float(x), 1), round(float(y), 1)] for x, y in _rdp(L[:, :2], 1.0)],
                stops=[{"label": n, "x": x, "y": y} for n, x, y in TOUR["stops"]])
    views = [{"id": i, "label": n, "x": x, "y": y, "text": t} for i, n, (x, y), t in VIEWS]
    races._write(FROZEN, {"version": 1, "default": DEFAULT, "spots": out, "views": views, "tour": tour}, indent=1)
    print("drive: %.1f km, %.0f min of quiet driving" % (length / 1000, minutes))


def load(path=FROZEN):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ into the base
def sphere(s):
    """The SpawnSphere of a place."""
    return {"name": PREFIX + s["id"], "class": "SpawnSphere", "position": [s["x"], s["y"], round(s["z"] + spawns.LIFT, 3)],
            "dataBlock": "SpawnSphereMarker", "enabled": "1", "radius": 1, "rotationMatrix": spawns._rot(s["heading"]),
            "homingCount": "0", "indoorWeight": "1", "isAIControlled": "0", "lockCount": "0", "outdoorWeight": "1",
            "sphereWeight": "1", "__parent": "PlayerDropPoints"}


def install(roads, ground, inside=lambda x, y: True, log=print, data=None):
    """({"spots", "views", "tour"} of this base, the spawn points): every place checked on this base's roads and cells."""
    data = data or load()
    R = spawns.Roads(roads)
    table = {t[0]: t for t in SPOTS}
    kept = []
    for s in data["spots"]:
        s = dict(s)
        if not inside(s["x"], s["y"]):
            log("sight %s left out: its zone is not in the level" % s["id"])
            continue
        surfaces = spawns.SURFACES if s["drive"] >= spawns.OWN_DRIVE else spawns.TRACK_SURFACES
        zr = road_z(R, s["x"], s["y"], s["z"])
        ok, why, zs = (False, "no AI road there", None) if zr is None else spawns.check(ground, s["x"], s["y"], zr, s["heading"], surfaces)
        if not ok:
            _, _, _, look, _, opt = table[s["id"]]
            got = find(R, ground, (s["x"], s["y"]), look, opt.get("r", RADIUS), s["drive"])
            if got is None:
                log("WARNING sight %s left out: %s, and no free lane near it" % (s["id"], why))
                continue
            log("sight %s moved %.0f m: %s" % (s["id"], math.dist(got[:2], (s["x"], s["y"])), why))
            s["x"], s["y"], zs, s["heading"] = (float(v) for v in got)
        s["z"] = float(zs)
        kept.append(s)
    ids = {s["id"] for s in kept}
    tour = data["tour"] if data["tour"]["start"] in ids and all(inside(*p) for p in data["tour"]["line"]) else None
    log("sights: %d of %d spawn points, drive %s" % (len(kept), len(data["spots"]), "in" if tour else "left out"))
    return ({"spots": kept, "views": [v for v in data["views"] if inside(v["x"], v["y"])], "tour": tour},
            [sphere(s) for s in kept])


def info_entries(got, dst):
    """The level selector's entries (info.json spawnPoints), the start first; the pictures are copied into the level."""
    out = []
    for s in sorted(got["spots"], key=lambda s: s["id"] != DEFAULT):
        e = {"objectname": PREFIX + s["id"], "translationId": s["label"]}
        p = os.path.join(PICTURES, s["id"] + ".jpg")
        if os.path.exists(p):
            e["preview"] = PREFIX + s["id"] + ".jpg"
            shutil.copyfile(p, os.path.join(dst, e["preview"]))
        out.append(e)
    return out


def map_entries(got):
    """What the M map needs (map.json "sights", "tour"): name = the spawn point, null where no road goes."""
    def pic(i):
        return PREFIX + i + ".jpg" if os.path.exists(os.path.join(PICTURES, i + ".jpg")) else None
    sights = [{"name": PREFIX + s["id"], "label": s["label"], "text": s["text"], "x": round(s["x"], 1), "y": round(s["y"], 1),
               "picture": pic(s["id"])} for s in got["spots"]]
    sights += [{"name": None, "id": v["id"], "label": v["label"], "text": v["text"], "x": v["x"], "y": v["y"],
                "picture": pic(v["id"])} for v in got["views"]]
    t = got["tour"]
    return sights, dict(t, start=PREFIX + t["start"]) if t else None


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "make":
        make(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        sys.exit(__doc__)
