"""The pictures of the sights on the map page (dati/spots/<id>.jpg, 640x360), drawn from the zones' own packed levels with
pipeline/perf_view.py: from the driver's seat of the start, or from behind and above it towards the sight (SIGHT). Nothing here is a
photo. perf_view draws a tree as one plain lump; near the start that hid the lake and the houses behind a green
hexagon, so here the near crowns are clouds of small leaves.

    GH_TOKEN=... python spots_pictures.py TAG WORKDIR [id ...]      # TAG: the release with the zones; ~5 min for all
"""
import collections, json, math, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]

OUT = os.path.join(HERE, "dati", "spots")
SIZE = (640, 360)
FOV = 52
API = "https://api.github.com/repos/wintrymichi/magliasinaNG/releases/assets/%s"
# from behind and above, looking at the sight; every other one as the driver sees it
SIGHT = {"lugano_lac", "lugano_cornaredo", "foxtown", "chiasso", "locarno_castello", "madonna_del_sasso", "ascona",
         "verzasca", "corippo", "bosco_gurin", "mogno", "biasca", "ambri", "mendrisio"}


def view(s, look):
    """The view of a spot of dati/spots.json; `look`: the point of its sight."""
    x, y, z, h = s["x"], s["y"], s["z"], s["heading"]
    c, n = math.cos(h), math.sin(h)
    if s["id"] in SIGHT:
        return dict(name=s["id"], eye=[x - 7 * c, y - 7 * n, z + 3.2], look=[*look, z + 8])
    return dict(name=s["id"], eye=[x, y, z + 1.6], look=[x + 30 * c, y + 30 * n, z + 2.6])


def leaves(n=1500, seed=5):
    """A crown in the unit ball: n small two-sided leaf triangles on a lumpy shell, and a trunk below it."""
    rng = np.random.default_rng(seed)
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    lumps = rng.normal(size=(9, 3))
    lumps /= np.linalg.norm(lumps, axis=1)[:, None]
    r = 0.66 + 0.34 * np.clip((d @ lumps.T).max(1), 0, 1) ** 3
    c = d * (r * rng.uniform(0.8, 1.0, n))[:, None]
    v = (c[:, None] + rng.normal(size=(n, 3, 3)) * 0.06).reshape(-1, 3)
    t = np.arange(3 * n).reshape(-1, 3)
    a = np.arange(6) * math.pi / 3
    ring = np.column_stack([np.cos(a) * 0.05, np.sin(a) * 0.05])
    k, i = len(v), np.arange(6)
    v = np.concatenate([v, np.column_stack([ring, np.full(6, -1.63)]), np.column_stack([ring, np.full(6, 0.0)])])
    j = (i + 1) % 6
    t = np.concatenate([t, np.column_stack([k + i, k + j, k + 6 + i]), np.column_stack([k + j, k + 6 + j, k + 6 + i])])
    return v, np.concatenate([t, t[:, ::-1]])


def draw(root, views_json, out):
    """One zone, in a process of its own."""
    sys.path.append(os.path.join(HERE, "..", "pipeline"))
    import perf_view as pv
    far, near = pv._crowns()[1], leaves()
    pv._crowns = lambda: (near, far)
    pv.TREE_FULL = 250.0
    sys.argv = ["perf_view.py", root, out, "--views", views_json, "--size", "960x540", "--fov", str(FOV)]
    pv.main()


def zone(k, spots, look, ids, work):
    d = os.path.join(work, k)
    os.makedirs(d, exist_ok=True)
    for i, n in enumerate([k + ".zip", *("%s_part%d.zip" % (k, q) for q in (2, 3))]):
        if n in ids:
            z = "%s/%d.zip" % (d, i)
            with open(z, "wb") as f:
                subprocess.run(["curl", "-sSfL", "--retry", "5", "--retry-all-errors", "-H", "Authorization: Bearer " + os.environ["GH_TOKEN"],
                                "-H", "Accept: application/octet-stream", API % ids[n]], check=True, stdout=f)
            subprocess.run(["unzip", "-q", "-o", z, "levels/%s/*" % k, "-d", d], check=True)
            os.remove(z)
    f = os.path.join(d, "views.json")
    with open(f, "w") as o:
        json.dump([view(s, look[s["id"]]) for s in spots], o)
    subprocess.run([sys.executable, os.path.abspath(__file__), "--zone", d, f, os.path.join(work, "pics")], check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(d)
    print(k, *(s["id"] for s in spots), flush=True)


def shrink(work, ids=()):
    from PIL import Image
    import spots
    os.makedirs(OUT, exist_ok=True)
    for s in spots.load()["spots"]:
        p = os.path.join(work, "pics", s["id"] + ".png")
        if os.path.exists(p) and (not ids or s["id"] in ids):
            Image.open(p).convert("RGB").resize(SIZE, Image.LANCZOS).save(os.path.join(OUT, s["id"] + ".jpg"), quality=84, optimize=True)


def main(tag, work, only=()):
    import races
    import spots
    import region_plan
    ids = region_plan.zone_assets([tag])
    look = {t[0]: t[3] for t in spots.SPOTS}
    by = collections.defaultdict(list)
    for s in spots.load()["spots"]:
        if not only or s["id"] in only:
            by[races.zone_of(s["x"], s["y"])].append(s)
    os.makedirs(os.path.join(work, "pics"), exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda k: zone(k, by[k], look, ids, work), sorted(by, key=lambda k: -len(by[k]))))
    shrink(work, only)


if __name__ == "__main__":
    if sys.argv[1] == "--zone":
        draw(*sys.argv[2:])
    else:
        main(sys.argv[1], sys.argv[2], sys.argv[3:])
