"""What every building of Ticino is used for, from the public register of buildings (GWR/REA of the BFS/UST), for the steps that run on
finished levels, where the register of the build is gone.

    python building_register.py DST        downloads the register (download_gwr.fetch) and writes the extract: building_register.yml does it
    Register().of(hull)                     -> (class, floors, year) of the building with that plan

beamng/dati/registro_ticino.npz: x, y (m of the level, 0.5 m), use (GKLAS, or GKAT where the class is missing), floors (GASTW, 0 unknown),
year (GBAUJ or the middle of the period, 0 unknown), area (GAREA, 0 unknown). Source: BFS/UST, Registro federale degli edifici e delle abitazioni.
"""
import csv, io, os, sys, zipfile
import numpy as np
from config import PROJECT, lv95_to_local

FILE = os.path.join(PROJECT, "dati", "registro_ticino.npz")
PERIOD = {8011: 1880, 8012: 1932, 8013: 1953, 8014: 1965, 8015: 1975, 8016: 1983, 8017: 1988, 8018: 1993, 8019: 1998, 8020: 2003,
          8021: 2008, 8022: 2013, 8023: 2020}


def rows_of(f):
    """[(x, y, use, floors, year, area)] of the buildings that stand, from the register's table of buildings."""
    out = []
    num = lambda r, k: int(r[k]) if (r.get(k) or "").strip().isdigit() else 0
    for r in csv.DictReader(f, delimiter="\t"):
        if num(r, "GSTAT") not in (0, 1003, 1004, 1005):
            continue
        try:
            x, y = lv95_to_local(float(r["GKODE"]), float(r["GKODN"]))
        except ValueError:
            continue
        out.append((x, y, num(r, "GKLAS") or num(r, "GKAT"), min(num(r, "GASTW"), 99), num(r, "GBAUJ") or PERIOD.get(num(r, "GBAUP"), 0),
                    min(num(r, "GAREA"), 65535)))
    return out


def write(rows, dst):
    a = np.array(rows, float)
    a = a[np.lexsort((a[:, 0], a[:, 1]))]                      # neighbours together: smaller
    np.savez_compressed(dst, x=np.round(a[:, 0] * 2).astype(np.int32), y=np.round(a[:, 1] * 2).astype(np.int32),
                        use=a[:, 2].astype(np.uint16), floors=a[:, 3].astype(np.uint8), year=a[:, 4].astype(np.uint16), area=a[:, 5].astype(np.uint16))
    return len(a)


class Register:
    def __init__(self, path=FILE):
        from scipy.spatial import cKDTree
        z = np.load(path)
        self.P = np.c_[z["x"], z["y"]] / 2.0
        self.use, self.floors, self.year = z["use"].astype(int), z["floors"].astype(int), z["year"].astype(int)
        self.tree = cKDTree(self.P)

    def of(self, hull):
        """(use, floors, year) of the entry inside a plan (the one nearest to its middle), else of one within 3 m of it, else zeros."""
        import shapely
        c = hull.centroid
        r = np.hypot(hull.bounds[2] - hull.bounds[0], hull.bounds[3] - hull.bounds[1]) / 2 + 3
        i = np.array(self.tree.query_ball_point((c.x, c.y), r), int)
        if not len(i):
            return 0, 0, 0
        d = shapely.distance(hull, shapely.points(self.P[i]))
        far = np.hypot(*(self.P[i] - (c.x, c.y)).T)
        k = np.lexsort((far, d > 0.01))[0]
        return (int(self.use[i[k]]), int(self.floors[i[k]]), int(self.year[i[k]])) if d[k] < 3 else (0, 0, 0)


if __name__ == "__main__":
    import download_gwr
    with zipfile.ZipFile(download_gwr.fetch("ti")) as z:
        name = [n for n in z.namelist() if n.lower().startswith("gebaeude") and n.endswith(".csv")][0]
        n = write(rows_of(io.TextIOWrapper(z.open(name), encoding="utf-8")), sys.argv[1] if len(sys.argv) > 1 else FILE)
    print("register:", n, "buildings of Ticino")
