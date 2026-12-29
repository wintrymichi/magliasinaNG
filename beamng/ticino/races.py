"""The hill climbs and rally stages of the Ticino level (michi, 2026-12-25: "aggiungi le cronoscalate a tua scelta nel
ticino E nel launcher ... anche i percorsi rally ticino, tutti").

RACES is the table: 1xx the hill climbs (the old Ticino climbs of the '20s-'70s that can be told on today's roads, and
the famous pass roads), 2xx the special stages of the Rally del Ticino since 2002. The stage "Malcantone" of 2026 is
the Malcantone map's own mission 005 with the same checkpoints, so its times go to the same leaderboard.

make     works the routes out over the AI roads of a level (its ai/roads.json) and writes the missions, frozen, into
         dati/missions/timeTrial/<id>/ and the catalogue dati/races.json. By hand, once: a route worked out again on other
         AI roads has other checkpoints, and the leaderboard server (classifiche/worker/src/routes.json) refuses its
         runs. Give the ids to make only those (new ones).
install  (region_base.py) puts the frozen missions into the base: heights on the AI roads the base has now, a spawn point
         race_<id> at every start (the launcher starts the game there), the catalogue for the M map with its lines.

    python races.py make <roads.json> [id ...]        python races.py check <roads.json>
"""
import json
import math
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PIPELINE = os.path.join(HERE, "..", "pipeline")
LEVEL = "ticino"
DATA = os.path.join(HERE, "dati")
MISSIONS = os.path.join(DATA, "missions", "timeTrial")
CATALOGUE = os.path.join(DATA, "races.json")
EXACT_LINES = os.path.join(HERE, "dati", "race_lines.json")
# The Malcantone's own time trials, all of them, the very same in both maps (michi, 2026-12-29: "quelle del Malcantone le voglio
# tutte e poi aggiungi quelle altre che sono del Ticino"): one set of files for the Malcantone (race_ground.py) and the Ticino, so
# the same start, finish and checkpoints, and one leaderboard. The names are the launcher's (Core/Text.cs race.00x)
MALCANTONE = os.path.join(HERE, "..", "dati", "missions")
SHARED = {
    "001-Magliaso_Pura": ("climb", "Cronoscalata Magliaso – Pura"),
    "002-Penudria": ("climb", "Cronoscalata della Penudria"),
    "003-Astano_Banco": ("climb", "Tornanti Astano – Banco"),
    "004-Giro_villaggi": ("rally", "Giro dei villaggi Novaggio – Breno"),
    "005-Prova_speciale_Aranno": ("rally", "Prova speciale rally Novaggio – Aranno"),
}

POWER = 4.0                  # a road costs length / drivability ** POWER
JOIN, JOIN_DZ = 2.5, 4.0     # m: the nodes of two AI roads this close are one junction
ONE_WAY = 20.0               # a one-way road against its way costs this many times more
REACH, REACH_DZ = 12.0, 8.0  # m: the AI road of a frozen checkpoint, in plan and in height
AI_LIFT = 0.1                # m of a start or recovery position over a checkpoint's height: races.recovery's 0.3
LIFT = 0.3
SPAWN_LIFT = 0.8             # as build_level.stage_spawns
LINE_TOL = 6.0               # m: the catalogue's line (launcher, M map)
PROFILE = 60                 # heights along the race in the catalogue (the launcher draws them)
ZONE_M = 7680.0              # the zones' cores (zones/ti/*.json core_local), ti_0_0's south-west corner:
ZONE_X0, ZONE_Y0 = -3390.0, -891.0

# id, kind, name, description, waypoints (local metres), difficulty, options: length (m, cut at the end), laps, year
RACES = [
    ("101-Monte_Bre", "climb", "Cassarate – Monte Brè",
     "La vecchia cronoscalata sopra Lugano: da Cassarate per i tornanti di Aldesago fino a Brè paese, 500 m più su.",
     [(8000, 1400), (8482, 1951), (9793, 2313)], 45, {}),
    ("102-Paradiso_Ciona", "climb", "Paradiso – Ciona",
     "Da Paradiso per Pazzallo e Carabbia fino a Ciona, sulla dorsale del San Salvatore. Corsa negli anni d'oro delle "
     "cronoscalate ticinesi.", [(5997, -195), (5600, -3100)], 40, {}),
    ("103-Agno_Iseo", "climb", "Agno – Iseo",
     "Da Agno per Vernate fino a Iseo, sopra il golfo: 435 m di dislivello tra vigne e boschi di castagni.",
     [(2479, 730), (950, 2000)], 40, {}),
    ("104-Mendrisio_Bellavista", "climb", "Mendrisio – Bellavista",
     "La strada del Monte Generoso: da Mendrisio per Salorino fino alla Bellavista, stretta e nel bosco, 800 m di "
     "dislivello.", [(9522, -13337), (9755, -12502), (11300, -9500)], 60, {}),
    ("105-Chiasso_Pedrinate", "climb", "Chiasso – Pedrinate",
     "La più corta e la più a sud della Svizzera: due chilometri e mezzo dal centro di Chiasso alla collina del Penz.",
     [(12950, -17760), (11565, -18237)], 30, {}),
    ("106-Monte_Ceneri", "climb", "Giubiasco – Monte Ceneri",
     "Il lungo rettilineo del Piano di Magadino, poi i tornanti della Cantonale fino al passo del Ceneri.",
     [(10300, 20000), (5700, 17480), (4640, 17130), (4500, 16950), (3200, 15900)], 35, {}),
    ("107-Sasso_Corbaro", "climb", "Bellinzona – Sasso Corbaro",
     "Dal centro di Bellinzona al castello più alto dei tre, una rampa di tornanti sopra la città.",
     [(11820, 22685), (12190, 22080)], 40, {}),
    ("108-Alpe_di_Neggia", "climb", "Vira – Alpe di Neggia",
     "Dalla riva del Lago Maggiore al passo: quasi 1200 m di dislivello in poco più di dodici chilometri di tornanti.",
     [(-2500, 17000), (-2100, 13000)], 65, {"top": True}),
    ("109-Bosco_Gurin", "climb", "Cevio – Bosco Gurin",
     "Dalla Vallemaggia per Linescio e Cerentino fino al paese più alto del Ticino, 1100 m più su.",
     [(-20731, 34989), (-28329, 35862), (-29640, 35530)], 60, {}),
    ("110-Cari", "climb", "Faido – Carì",
     "La salita dei ciclisti: da Faido per Calpiogna e Campello fino a Carì, 900 m di dislivello e tornanti larghi.",
     [(-6540, 54188), (-4500, 55700), (-4870, 55700)], 50, {}),
    ("111-Tremola", "climb", "Airolo – Tremola – San Gottardo",
     "La strada più famosa del cantone: da Airolo per i ventiquattro tornanti in pavé della Tremola fino all'ospizio.",
     [(-21050, 59430), (-21700, 59405), (-22400, 59170), (-22370, 59330), (-22720, 59530), (-22500, 59920),
      (-23060, 59838), (-23550, 60650), (-24100, 61500), (-24350, 62250)], 70, {}),
    ("112-Diga_del_Luzzone", "climb", "Campo Blenio – Diga del Luzzone",
     "Da Campo Blenio ai piedi della diga e poi su, fino all'imbocco del coronamento, a 1600 m.",
     [(4250, 62850), (5755, 63926), (5814, 63882)], 45, {}),
    ("201-Valcolla", "rally", "Valcolla",
     "La prova regina del Rally del Ticino: Villa Luganese, Piandera, Maglio di Colla e ritorno sulla sponda opposta "
     "fin sotto Oggio. 14,5 km; nel 2021 si correva al contrario.",
     [(9222, 7318), (13040, 10290), (13900, 10700), (12569, 10280), (9400, 9180)], 70, {"length": 14470}),
    ("202-Valcolla_Mini", "rally", "Valcolla Mini",
     "La Valcolla corta del 2026, 8,4 km da Villa Luganese verso l'alta valle. Il punto esatto del traguardo è una "
     "stima.", [(9222, 7318), (13040, 10290), (13900, 10700), (12720, 10500)], 60, {"length": 8430}),
    ("203-Isone", "rally", "Isone",
     "L'anello della piazza d'armi di Isone: un giro solo, stretto e tutto curve, tra 760 e 1040 m.",
     [(9700, 16110), (9900, 16150), (9950, 16610), (9100, 16400), (8500, 15880), (9000, 15600), (9690, 16108)], 65,
     {"length": 6740}),
    ("204-Isone_Triple", "rally", "Isone Triple",
     "La prova di Isone come dal 2022 al 2024: tre giri dell'anello della piazza d'armi, oltre 20 km.",
     [(9700, 16110), (9900, 16150), (9950, 16610), (9100, 16400), (8500, 15880), (9000, 15600), (9700, 16110)], 75,
     {"laps": 3, "length": 20730}),
    ("205-Penz", "rally", "Penz",
     "Il Mendrisiotto del Rally del Ticino 2022-2024: la zona industriale di Balerna, Seseglio, Pedrinate e la discesa "
     "su Chiasso.",
     [(10950, -16870), (10320, -16700), (10484, -18107), (11565, -18237), (12950, -17760)], 55, {"length": 6600}),
    ("206-Balerna", "rally", "Balerna",
     "La prova spettacolo tra i capannoni di Balerna: due giri, 3,5 km. Il tracciato dell'anello è una stima sulle "
     "strade della zona.",
     [(11000, -16924), (11362, -17045), (11131, -17053), (10898, -17078), (10800, -17052), (10722, -17023), (10709, -16945),
      (10770, -16848), (11000, -16924)], 45, {"laps": 2}),
    ("207-Nara", "rally", "Nara",
     "La più lunga del Rally del Ticino, corsa nel 2021: da Acquarossa su per Leontica alle pendici del Nara a 1570 m e "
     "giù fino a Olivone, 24,5 km.",
     [(4530, 51600), (3255, 51704), (1700, 52500), (1500, 54900), (4104, 59893)], 75, {"length": 24460}),
    ("208-Morcote_Carona", "rally", "Vico Morcote – Carona",
     "Dal Rally del Ticino del 2002: dal lago per Vico Morcote e l'Alpe Vicania fino a Carona.",
     [(4440, -6954), (5090, -3913)], 55, {}),
    ("209-Pura_Miglieglia", "rally", "Pura – Miglieglia",
     "Dal Rally del Ticino del 2002: Pura, Curio, Novaggio e Miglieglia, sulla cantonale dell'Alto Malcantone.",
     [(434, -945), (-581, 1085), (-950, 1994), (-1025, 3502)], 50, {}),
]


KIND_IT = {"climb": "Cronoscalata", "rally": "Prova speciale"}     # the mission's name: before the race's


# ------------------------------------------------------------------ the roads
def read_roads(path):
    with open(path, encoding="utf-8") as f:
        roads = [json.loads(line) for line in f if line.strip()]
    return [r for r in roads if len(r.get("nodes") or []) > 1]


def _pipeline():
    """The Malcantone's races.py (mission format, medal times), for this level."""
    os.environ.setdefault("MAGLIASO_ROOT", PIPELINE)          # config.py asks for it; nothing is read or written there
    sys.path.insert(0, PIPELINE)
    import importlib.util
    spec = importlib.util.spec_from_file_location("malcantone_races", os.path.join(PIPELINE, "races.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.LEVEL_NAME = LEVEL
    return m


class Graph:
    """The AI roads as one graph of their nodes; one-way roads are taken against their way only for lack of another."""

    def __init__(self, roads):
        from scipy.sparse import coo_matrix
        from scipy.spatial import cKDTree
        P, W, K, D, rows, cols, cost, off = [], [], [], [], [], [], [], 0
        for k, r in enumerate(roads):
            N = np.asarray(r["nodes"], float)
            drive = float(r.get("drivability", 1.0))
            P.append(N[:, :3])
            W.append(N[:, 3])
            K.append(np.full(len(N), k))
            D.append(np.full(len(N), drive))
            seg = np.linalg.norm(np.diff(N[:, :2], axis=0), axis=1) / max(drive, 0.05) ** POWER
            i = np.arange(off, off + len(N) - 1)
            back = ONE_WAY if r.get("oneWay") in (True, 1, "1", "true") else 1.0
            rows += [i, i + 1]
            cols += [i + 1, i]
            cost += [seg, seg * back]
            off += len(N)
        self.P, self.W, self.K, self.D = (np.concatenate(v) for v in (P, W, K, D))
        self.tree = cKDTree(self.P[:, :2])
        pairs = self.tree.query_pairs(JOIN, output_type="ndarray")
        pairs = pairs[(self.K[pairs[:, 0]] != self.K[pairs[:, 1]])
                      & (np.abs(self.P[pairs[:, 0], 2] - self.P[pairs[:, 1], 2]) < JOIN_DZ)]
        d = np.linalg.norm(self.P[pairs[:, 0]] - self.P[pairs[:, 1]], axis=1) + 0.01
        rows += [pairs[:, 0], pairs[:, 1]]
        cols += [pairs[:, 1], pairs[:, 0]]
        cost += [d, d]
        self.G = coo_matrix((np.concatenate(cost) + 1e-6, (np.concatenate(rows), np.concatenate(cols))),
                            shape=(off, off)).tocsr()

    def line(self, route):
        """(n, 4) x, y, z, width along the shortest ways between the waypoints."""
        from scipy.sparse.csgraph import dijkstra
        nodes = [int(self.tree.query(p)[1]) for p in route]
        out = []
        for a, b in zip(nodes, nodes[1:]):
            dist, pred = dijkstra(self.G, indices=a, return_predecessors=True)
            if not np.isfinite(dist[b]):
                raise ValueError("no way over the AI roads from %s to %s" % (self.P[a], self.P[b]))
            leg = [b]
            while leg[-1] != a:
                leg.append(int(pred[leg[-1]]))
            out += leg[::-1][1 if out else 0:]
        keep = [out[0]]
        for n in out[1:]:
            if math.dist(self.P[n, :2], self.P[keep[-1], :2]) > 0.05:
                keep.append(n)
        return np.column_stack([self.P[keep], self.W[keep]])


def trace(P, graph, race):
    """(L, s) of a race: its line every metre and the arc lengths."""
    _, _, _, _, route, _, opt = race
    L = graph.line(route)
    L = np.vstack([L] + [L[1:]] * (opt.get("laps", 1) - 1))
    L, s = P.resample(L)
    if opt.get("laps", 1) == 1:
        L, s = P.trim_ends(L, s)
    if opt.get("top"):                                    # a pass: the finish at its highest point
        k = int(np.argmax(L[:, 2]))
        L, s = L[:k + 1], s[:k + 1]
    if "length" in opt:
        k = int(np.searchsorted(s, opt["length"] + 1e-6))
        L, s = L[:k], s[:k]
    return L, s


def overlaps(L, s, near=1.0, apart=60.0):
    """Metres of the line that run over the line itself (a waypoint on a side road: there and back)."""
    from scipy.spatial import cKDTree
    k = slice(None, None, 3)
    p, q = L[k, :3] * [1, 1, 0.3], s[k]
    pairs = cKDTree(p).query_pairs(near, output_type="ndarray")
    if not len(pairs):
        return 0
    far = np.abs(q[pairs[:, 0]] - q[pairs[:, 1]]) > apart
    return 3 * len(np.unique(pairs[far]))


# ------------------------------------------------------------------ the catalogue
def simplify(p, tol=LINE_TOL):
    from worldmap import _rdp
    return [[int(round(x)), int(round(y))] for x, y in _rdp(np.asarray(p, float)[:, :2], tol)]


def zone_of(x, y):
    def n(v):
        return "m%d" % -v if v < 0 else str(v)
    return "ti_%s_%s" % (n(int((x - ZONE_X0) // ZONE_M)), n(int((y - ZONE_Y0) // ZONE_M)))


def zones_of(L):
    out = []
    for x, y in np.asarray(L, float)[:, :2]:
        z = zone_of(x, y)
        if z not in out:
            out.append(z)
    return out


def entry(rid, kind, name, L, s, opt=None):
    z = L[:, 2]
    return {"id": rid, "kind": kind, "name": name, "length_m": int(round(s[-1])),
            "climb_m": int(round(climb(z))), "from_m": int(round(z[0])), "to_m": int(round(z[-1])),
            "low_m": int(round(z.min())), "high_m": int(round(z.max())), "laps": (opt or {}).get("laps", 1),
            "spawn": "race_" + rid, "zones": zones_of(L), "line": simplify(L[:len(L) // (opt or {}).get("laps", 1) + 2]),
            "profile": [int(round(v)) for v in np.interp(np.linspace(0, s[-1], PROFILE), s, z)]}


def climb(z, step=10):
    """The metres climbed along the line, over 10 m steps (the nodes' centimetres are no climb)."""
    return float(np.clip(np.diff(np.r_[z[::step], z[-1]]), 0, None).sum())


def make(roads_path, only=()):
    P, graph = _pipeline(), Graph(read_roads(roads_path))
    known = {r["id"]: r for r in read_catalogue()} if os.path.exists(CATALOGUE) else {}
    for race in RACES:
        rid, kind, name, desc, _, diff, opt = race
        if only and rid not in only and rid[:3] not in only:
            continue
        L, s = trace(P, graph, race)
        title = "%s %s" % (KIND_IT[kind], name)
        rj, start = P.race_path(rid, title, desc, L, s, diff)
        info = P.mission_info(rid, title, desc, start, P.lap_time(L, s))
        d = os.path.join(MISSIONS, rid)
        os.makedirs(d, exist_ok=True)
        for f, o in (("race.race.json", rj), ("info.json", info)):
            _write(os.path.join(d, f), o)
        known[rid] = entry(rid, kind, name, L, s, opt)
        known[rid]["gold_s"] = info["missionTypeData"]["goldTime"]
        print("%-26s %6.2f km  %4d -> %4d m  climb %4d  %2d checkpoints  gold %4d s  over itself %d m  %s" % (
            rid, s[-1] / 1000, L[0, 2], L[-1, 2], known[rid]["climb_m"], len(rj["pathnodes"]) - 2,
            info["missionTypeData"]["goldTime"], overlaps(L, s), " ".join(known[rid]["zones"])), flush=True)
    for rid in SHARED:
        known[rid] = shared_entry(P, graph, rid)
    order = list(SHARED) + [r[0] for r in RACES if r[1] == "climb"] + [r[0] for r in RACES if r[1] == "rally"]
    _write(CATALOGUE, {"version": 1, "level": LEVEL, "races": [known[i] for i in order if i in known]}, indent=None)


def shared_entry(P, graph, rid):
    """The catalogue's entry of a time trial of the Malcantone, its line over the AI roads between its own checkpoints."""
    race, info = read_mission(os.path.join(MALCANTONE, rid))
    L, s = P.resample(graph.line([n["pos"][:2] for n in race["pathnodes"]]))
    e = entry(rid, *SHARED[rid], L, s)
    e["gold_s"] = info["missionTypeData"]["goldTime"]
    e["malcantone"] = True
    return e


# ------------------------------------------------------------------ files
def _write(path, obj, indent=1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=indent, ensure_ascii=False, separators=(",", ":") if indent is None else None)
        f.write("\n")
    os.replace(path + ".tmp", path)


def read_catalogue(path=CATALOGUE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["races"]


def read_mission(d):
    out = []
    for f in ("race.race.json", "info.json"):
        with open(os.path.join(d, f), encoding="utf-8") as fh:
            out.append(json.load(fh))
    return out


def folder(rid):
    return os.path.join(MALCANTONE if rid in SHARED else MISSIONS, rid)


# ------------------------------------------------------------------ into the base
class Heights:
    """The height of the AI road nearest a point: in plan within REACH, in height within REACH_DZ (a bridge or the road
    under it), else None."""

    def __init__(self, roads, points):
        # only the roads near the points: a base has 1.3 million nodes
        cells = {(int(x // 64) + i, int(y // 64) + j) for x, y, *_ in points for i in (-1, 0, 1) for j in (-1, 0, 1)}
        A, B = [], []
        for r in roads:
            n = np.asarray(r["nodes"], float)[:, :3]
            k = [i for i in range(len(n) - 1) if (int(n[i, 0] // 64), int(n[i, 1] // 64)) in cells
                 or (int(n[i + 1, 0] // 64), int(n[i + 1, 1] // 64)) in cells]
            if k:
                A.append(n[k])
                B.append(n[np.array(k) + 1])
        self.A = np.concatenate(A) if A else np.zeros((0, 3))
        self.B = np.concatenate(B) if B else np.zeros((0, 3))

    def at(self, x, y, z):
        if not len(self.A):
            return None
        d = self.B[:, :2] - self.A[:, :2]
        t = np.clip(((np.array([x, y]) - self.A[:, :2]) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        q = self.A + t[:, None] * (self.B - self.A)
        plan, dz = np.hypot(q[:, 0] - x, q[:, 1] - y), np.abs(q[:, 2] - z)
        ok = (plan < REACH) & (dz < REACH_DZ)
        if not ok.any():
            return None
        k = np.flatnonzero(ok)[np.argmin((plan + dz)[ok])]
        return float(q[k, 2])


def seat(race, info, heights):
    """The mission's positions at the height of the AI roads of this level; x and y never change. Returns how many
    positions have no road (they keep their height) and the largest change."""
    lost, most = 0, 0.0
    for key, up in (("pathnodes", 0.0), ("startPositions", LIFT)):
        for o in race[key]:
            x, y, z = o["pos"]
            h = heights.at(x, y, z - up)
            if h is None:
                lost += 1
                continue
            most = max(most, abs(h + up - z))
            o["pos"][2] = round(h + up, 3)
    first = next(p for p in race["startPositions"] if p["oldId"] == race["defaultStartPosition"])
    info["startTrigger"].update(level=LEVEL, pos=list(first["pos"]), rot=list(first["rot"]))
    return lost, round(most, 2)


def localise(info, rid):
    """info.json of a mission of another level, for this one (the Malcantone's)."""
    for lay in info["layers"]:
        if lay.get("isMissionFolderDir"):
            lay["dir"] = f"/gameplay/missions/{LEVEL}/timeTrial/{rid}/"


def start_way(race):
    """(x, y, z, theta) of the forward start: the way to the start line."""
    first = next(p for p in race["startPositions"] if p["oldId"] == race["defaultStartPosition"])
    line = next(n for n in race["pathnodes"] if n["oldId"] == race["startNode"])
    x, y, z = first["pos"]
    return x, y, z - LIFT, math.atan2(line["pos"][1] - y, line["pos"][0] - x)


def spawn_sphere(rid, race):
    """The spawn point race_<id> on the race's start position (the circle that offers the race is round it)."""
    x, y, z, th = start_way(race)
    c, s = math.cos(th + math.pi / 2), math.sin(th + math.pi / 2)      # bng.rot_local_x_to, as every spawn point
    return {"name": "race_" + rid, "class": "SpawnSphere", "position": [round(x, 3), round(y, 3), round(z + SPAWN_LIFT, 3)],
            "dataBlock": "SpawnSphereMarker", "enabled": "1", "radius": 1,
            "rotationMatrix": [c, s, 0, -s, c, 0, 0, 0, 1], "homingCount": "0", "indoorWeight": "1", "isAIControlled": "0",
            "lockCount": "0", "outdoorWeight": "1", "sphereWeight": "1", "__parent": "PlayerDropPoints"}


def install(out, roads, zones=None, log=print):
    """The races whose zones are all in the level into <out>/gameplay/missions/ticino/timeTrial. Returns (their entries of
    the catalogue, their spawn points)."""
    base = os.path.join(out, "gameplay", "missions", LEVEL, "timeTrial")
    shutil.rmtree(base, ignore_errors=True)
    todo = []
    for e in read_catalogue():
        if zones is not None and not set(e["zones"]) <= set(zones):
            log("race %s left out: zones not in the level: %s" % (e["id"], sorted(set(e["zones"]) - set(zones))))
            continue
        todo.append((e, *read_mission(folder(e["id"]))))
    heights = Heights(roads, [o["pos"] for _, race, _ in todo for k in ("pathnodes", "startPositions") for o in race[k]])
    entries, spawns = [], []
    for e, race, info in todo:
        lost, most = seat(race, info, heights)
        localise(info, e["id"])
        d = os.path.join(base, e["id"])
        _write(os.path.join(d, "race.race.json"), race)
        _write(os.path.join(d, "info.json"), info)
        if lost:
            log("WARNING race %s: %d positions with no AI road within %d m" % (e["id"], lost, REACH))
        log("race %s: heights moved by up to %.2f m" % (e["id"], most))
        entries.append(e)
        spawns.append(spawn_sphere(e["id"], race))
    return entries, spawns


def previews(out, entries, map_dir, size=(512, 288)):
    """preview.jpg and thumbnail.jpg of every race: the M map's tiles round the route, the route drawn on them."""
    from PIL import Image, ImageDraw
    with open(os.path.join(map_dir, "map.json"), encoding="utf-8") as f:
        info = json.load(f)
    w, h = size
    for e in entries:
        p = np.array(e["line"], float)
        lo, hi = p.min(0), p.max(0)
        mpp = max((hi[0] - lo[0]) * 1.25 / w, (hi[1] - lo[1]) * 1.25 / h, 2.0)
        whole = info["levels"][1:] or info["levels"]          # level 0 has only the tiles with roads
        lv = max((q for q in whole if q["mpp"] <= mpp), key=lambda q: q["mpp"], default=whole[0])
        k = lv["mpp"]
        cw, ch = int(round(w * mpp / k)), int(round(h * mpp / k))
        px, py = ((lo + hi) / 2 - [info["x0"], info["y1"]]) / [k, -k]
        left, top = int(px - cw / 2), int(py - ch / 2)
        img = Image.new("RGB", (cw, ch), tuple(info["bg"]))
        T = info["tile"]
        for i in range(left // T, (left + cw) // T + 1):
            for j in range(top // T, (top + ch) // T + 1):
                f = os.path.join(map_dir, str(lv["z"]), "%d_%d.jpg" % (i, j))
                if os.path.exists(f):
                    with Image.open(f) as t:
                        img.paste(t, (i * T - left, j * T - top))
        img = img.resize((w * 2, h * 2), Image.LANCZOS)
        f2 = 2 * w / cw
        q = [(((x - info["x0"]) / k - left) * f2, ((info["y1"] - y) / k - top) * f2) for x, y in p]
        dr = ImageDraw.Draw(img)
        dr.line(q, fill=(255, 255, 255), width=14, joint="curve")
        dr.line(q, fill=(226, 32, 40), width=8, joint="curve")
        for (x, y), c in ((q[-1], (20, 20, 20)), (q[0], (40, 200, 70))):
            dr.ellipse([x - 13, y - 13, x + 13, y + 13], fill=c, outline=(255, 255, 255), width=4)
        img = img.resize((w, h), Image.LANCZOS)
        d = os.path.join(out, "gameplay", "missions", LEVEL, "timeTrial", e["id"])
        img.save(os.path.join(d, "preview.jpg"), quality=88)
        img.resize((w // 2, h // 2), Image.LANCZOS).save(os.path.join(d, "thumbnail.jpg"), quality=88)


def map_entries(entries):
    """What the M map needs of the races (map.json "races"): the lines 1 m exact (race_maps.py) where they are made, the
    catalogue's cut the hairpins of the Tremola to spikes."""
    exact = {}
    if os.path.exists(EXACT_LINES):
        with open(EXACT_LINES, encoding="utf-8") as f:
            exact = {k: v["line"] for k, v in json.load(f)["races"].items()}
    return [{"name": e["spawn"], "label": e["name"], "kind": e["kind"], "length_m": e["length_m"], "climb_m": e["climb_m"],
             "from_m": e["from_m"], "to_m": e["to_m"], "laps": e["laps"], "gold_s": e.get("gold_s"), "profile": e["profile"],
             "malcantone": bool(e.get("malcantone")), "x": e["line"][0][0], "y": e["line"][0][1], "line": exact.get(e["id"]) or e["line"]} for e in entries]


def check(roads_path):
    """The frozen missions on the AI roads of a level: every position on a road, how far the heights are."""
    es = read_catalogue()
    todo = [(e["id"], *read_mission(folder(e["id"]))) for e in es]
    H = Heights(read_roads(roads_path), [o["pos"] for _, r, _ in todo for k in ("pathnodes", "startPositions") for o in r[k]])
    bad = 0
    for rid, race, info in todo:
        lost, most = seat(race, info, H)
        bad += lost
        print("%-26s %3d positions, %d with no road, heights moved by up to %.2f m" % (
            rid, len(race["pathnodes"]) + len(race["startPositions"]), lost, most))
    return bad


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "make":
        make(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) > 2 and sys.argv[1] == "check":
        sys.exit(1 if check(sys.argv[2]) else 0)
    else:
        sys.exit(__doc__)
