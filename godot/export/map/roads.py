#!/usr/bin/env python3
"""The roads the game's map and the key "nearest road" know: every road of the level, also the small ones the traffic leaves out.

    python godot/export/map/roads.py <roads.json> <osm_ticino.json.gz> [--out godot/game/ui/map/roads.bin]

roads.json is the level's `ai/roads.json` (in ticino_base_1.zip), the OpenStreetMap file gives the names of the streets, and the addresses
(addresses_ticino.csv.gz) those of the others. Needs numpy, scipy, numba.

File: uint32 size, then gzip of "MRDS", int32 version, int32 parts, and for each part: 16 bytes name, 1 byte kind (i, h, b), 3 empty, int32 numbers,
the numbers. A piece of road is straight and at most LONGEST m; pieces are sorted by the cell (CELL m) their middle is in.
  ax, ay, az, bx, by, bz   int32, cm from the corner of tile 0_0 in Godot's axes (y is the altitude)
  width                    byte, dm
  kind                     byte: 1 one way from a to b, 2 tunnel, and from bit 2 on the class: 0 track, 1 small road, 2 road, 3 main road
  name                     int16, line of the list of names, 0 none
  cell, first              int32: (row * 4096 + column) of a cell, in rising order, and its first piece; `first` has one more at the end
After the parts: int32 size and the names, one a line, UTF-8.
"""
import argparse, csv, gzip, json, os, struct, time
import numpy as np
from numba import njit
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
CORNER = np.array([-7230.0, -4731.0])
E0, N0, K = 2710830.0, 1094360.0, 1.0001374973449562
CELL, LONGEST = 128.0, 60.0
LOOSE = 0.2                           # m: how far the straight pieces may leave the road
BANNED = 0.25                         # drivability below: foot paths and closed roads
DOOR_M = 38.0                         # m from a road to the addresses that name it
NAME_M = 11.0                         # m from a road to the named street of OpenStreetMap


@njit(cache=True)
def keep_points(P, tol):
    """Douglas-Peucker in three dimensions, height counted double."""
    n = len(P)
    keep = np.zeros(n, np.bool_)
    keep[0] = keep[n - 1] = True
    todo = [(0, n - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = P[b] - P[a]
        dd = (d * d).sum()
        worst, at = tol, -1
        for i in range(a + 1, b):
            v = P[i] - P[a]
            t = min(max((v * d).sum() / dd, 0.0), 1.0) if dd > 0 else 0.0
            r = v - d * t
            far = np.sqrt((r * r).sum())
            if far > worst:
                worst, at = far, i
        if at > 0:
            keep[at] = True
            todo.append((a, at))
            todo.append((at, b))
    return keep


def pieces(path):
    """a (x, y, z), b, width, kind of every straight piece, metres of the level."""
    A, B, W, F = [], [], [], []
    for line in open(path, encoding="utf-8"):
        o = json.loads(line)
        drv = o["drivability"]
        if drv < BANNED or len(o["nodes"]) < 2:
            continue
        N = np.array([n[:4] for n in o["nodes"]], float)
        if N[:, 2].min() <= -100:
            continue
        P = N[:, :3] * (1, 1, 2)
        N = N[keep_points(P, LOOSE)]
        cls = 0 if drv < 0.45 else 1 if drv < 0.7 else 2 if drv < 0.93 else 3
        if o.get("flipDirection"):
            N = N[::-1]
        for p, q in zip(N[:-1], N[1:]):
            L = np.hypot(*(q - p)[:2])
            if L < 0.05:
                continue
            k = int(np.ceil(L / LONGEST))
            T = p + (q - p) * np.linspace(0, 1, k + 1)[:, None]
            A.append(T[:-1, :3]); B.append(T[1:, :3]); W.append((T[:-1, 3] + T[1:, 3]) / 2)
            F.append(np.full(k, bool(o.get("oneWay")) + 2 * (o["g"] == "tunnels") + 4 * cls))
    return np.concatenate(A), np.concatenate(B), np.concatenate(W), np.concatenate(F)


def street_points(path):
    """Points every 4 m of the named streets: place, direction, number of the name; and the names."""
    P, D, I, names = [], [], [], [""]
    num = {}
    for w in json.load(gzip.open(path))["ways"]:
        name = w[1].get("name")
        if not name or w[1].get("highway") in ("footway", "steps", "path", "cycleway", "platform", "corridor", "proposed", "construction"):
            continue
        E = np.array(w[3], float).reshape(-1, 2) / 10.0
        Q = (E - (E0, N0)) / K
        for p, q in zip(Q[:-1], Q[1:]):
            L = np.hypot(*(q - p))
            if L < 0.1:
                continue
            k = int(np.ceil(L / 4.0))
            P.append(p + (q - p) * ((np.arange(k) + 0.5) / k)[:, None])
            D.append(np.tile((q - p) / L, (k, 1)))
            if name not in num:
                num[name] = len(names)
                names.append(name)
            I.append(np.full(k, num[name]))
    return np.concatenate(P), np.concatenate(D), np.concatenate(I), names


def name_them(A, B, osm):
    P, D, I, names = street_points(osm)
    M, d = (A + B)[:, :2] / 2, (B - A)[:, :2]
    d /= np.hypot(*d.T)[:, None]
    far, j = cKDTree(P).query(M, k=12, distance_upper_bound=NAME_M)
    out = np.zeros(len(M), int)
    for k in range(far.shape[1] - 1, -1, -1):                # the nearest one wins: last
        ok = np.isfinite(far[:, k])
        ok[ok] &= np.abs((D[j[ok, k]] * d[ok]).sum(1)) > 0.8
        out[ok] = I[j[ok, k]]
    return out, names


def name_by_doors(A, B, name, names):
    """A road without a name in OpenStreetMap is called as the houses along it: when the addresses next to it are of one street."""
    with gzip.open(os.path.join(HERE, "addresses_ticino.csv.gz"), "rt", encoding="utf-8") as f:
        rows = [(r["street"].strip(), float(r["x"]), float(r["y"])) for r in csv.DictReader(f, delimiter=";") if r["number"] and r["street"].strip()]
    num = {n: i for i, n in enumerate(names)}
    who = np.array([num.setdefault(r[0], len(num)) for r in rows])
    names = list(num)
    far, j = cKDTree(np.array([r[1:] for r in rows])).query((A + B)[:, :2] / 2, k=3, distance_upper_bound=DOOR_M)
    w = np.where(np.isfinite(far), np.append(who, -1)[np.minimum(j, len(who))], -1)
    one = (w[:, 1] >= 0) & (w[:, 0] == w[:, 1]) & ((w[:, 2] == w[:, 0]) | (w[:, 2] < 0)) & (name == 0)
    return np.where(one, w[:, 0], name), names


def write(path, parts, names):
    b = b"MRDS" + struct.pack("<ii", 1, len(parts))
    for name, kind, v in parts:
        raw = np.asarray(v).astype({"i": "<i4", "h": "<i2", "b": "u1"}[kind]).tobytes()
        b += name.encode().ljust(16, b"\0") + kind.encode() + b"\0\0\0" + struct.pack("<i", len(v)) + raw
    t = "\n".join(names).encode("utf-8")
    b += struct.pack("<i", len(t)) + t
    with open(path, "wb") as f:
        f.write(struct.pack("<I", len(b)) + gzip.compress(b, 9, mtime=0))


def read(path):
    d = open(path, "rb").read()
    b, at, out = gzip.decompress(d[4:]), 12, {}
    for _ in range(struct.unpack_from("<i", b, 8)[0]):
        name, kind, n = b[at:at + 16].rstrip(b"\0").decode(), chr(b[at + 16]), struct.unpack_from("<i", b, at + 20)[0]
        out[name] = np.frombuffer(b, {"i": "<i4", "h": "<i2", "b": "u1"}[kind], n, at + 24)
        at += 24 + n * {"i": 4, "h": 2, "b": 1}[kind]
    return out, b[at + 4:].decode("utf-8").split("\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roads"); ap.add_argument("osm")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "game", "ui", "map", "roads.bin"))
    a = ap.parse_args()
    t0 = time.time()
    A, B, W, F = pieces(a.roads)
    name, names = name_them(A, B, a.osm)
    name, names = name_by_doors(A, B, name, names)
    used = np.unique(name[name > 0])
    new = np.zeros(len(names), int)
    new[used] = np.arange(1, len(used) + 1)
    name, names = new[name], [""] + [names[i] for i in used]
    M = (A + B)[:, :2] / 2 - CORNER
    c = np.floor(M / CELL).astype(int) + 512                # also a little west and south of the corner
    assert c.min() >= 0 and c.max() < 4096
    key = c[:, 1] * 4096 + c[:, 0]
    o = np.lexsort((A[:, 0], key))
    A, B, W, F, name, key = A[o], B[o], W[o], F[o], name[o], key[o]
    cells, first = np.unique(key, return_index=True)
    cm = lambda v: np.round(v * 100).astype(int)
    parts = [("ax", "i", cm(A[:, 0] - CORNER[0])), ("ay", "i", cm(A[:, 2])), ("az", "i", cm(CORNER[1] - A[:, 1])),
             ("bx", "i", cm(B[:, 0] - CORNER[0])), ("by", "i", cm(B[:, 2])), ("bz", "i", cm(CORNER[1] - B[:, 1])),
             ("width", "b", np.clip(np.round(W * 10), 0, 255)), ("kind", "b", F), ("name", "h", name), ("cell", "i", cells),
             ("first", "i", np.append(first, len(A)))]
    assert len(names) < 32768
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    write(a.out, parts, names)
    L = np.hypot(*(B - A)[:, :2].T)
    print(f"{len(A)} pieces, {L.sum() / 1000:.0f} km, {len(cells)} cells, {len(names)} names on {L[name > 0].sum() / L.sum():.0%} of the length "
          f"({L[(name > 0) & (F >= 8)].sum() / L[F >= 8].sum():.0%} of the roads and main roads), {os.path.getsize(a.out) / 1e6:.1f} MB, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
