#!/usr/bin/env python3
"""The lit windows and lamps of far villages (world/far_lights.gd): a part of the buildings of the public register (beamng/dati/
registro_ticino.npz) with the height of the nearest road of the traffic net, since the register has none.

    python godot/export/night_points.py [--out godot/game/world/night_points.bin]

File: number of points (int32), then x, y (int16, 4 m, metres of the map's corner), height (int16, m / 4) and tone (int16: 0 warm, 1 orange,
2 white) as four lists, gzip. Source: BFS/UST, Registro federale degli edifici e delle abitazioni."""
import argparse, gzip, os, struct
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGIN = np.array([-7230.0, -4731.0])        # the map's corner in metres of the level (manifest "origin")
ONE_IN = 3
NEAR = 160.0                                 # m to a road whose height is taken


def net_points(path):
    d = open(path, "rb").read()
    b = gzip.decompress(d[4:])
    at = 12
    for _ in range(struct.unpack_from("<i", b, 8)[0]):
        name, kind, n = b[at:at + 16].rstrip(b"\0").decode(), chr(b[at + 16]), struct.unpack_from("<i", b, at + 20)[0]
        at += 24
        size = n * {"f": 4, "i": 4, "h": 2, "b": 1}[kind]
        if name == "pt":
            return np.frombuffer(b, "<i4", n, at).reshape(-1, 3) * 0.01
        at += size
    raise SystemExit("no points in the net")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "game", "world", "night_points.bin"))
    a = ap.parse_args()
    z = np.load(os.path.join(HERE, "..", "..", "beamng", "dati", "registro_ticino.npz"))
    P = np.c_[z["x"], z["y"]] / 2.0 - ORIGIN
    rng = np.random.default_rng(2027)
    P = P[(z["area"] >= 40) & (rng.random(len(P)) < 1.0 / ONE_IN)]
    N = net_points(os.path.join(HERE, "..", "game", "traffic", "ticino.net"))         # x east, height, z south
    d, j = cKDTree(np.c_[N[:, 0], -N[:, 2]]).query(P)
    P, h = P[d < NEAR], N[j[d < NEAR], 1]
    tone = rng.choice(3, len(P), p=[0.62, 0.22, 0.16])
    cols = [np.round(P[:, 0] / 4), np.round(P[:, 1] / 4), np.round(h * 4), tone]
    assert all(abs(c).max() < 32767 for c in cols)
    raw = struct.pack("<i", len(P)) + b"".join(c.astype("<i2").tobytes() for c in cols)
    with open(a.out, "wb") as f:
        f.write(struct.pack("<i", len(raw)) + gzip.compress(raw, 9, mtime=0))
    print(f"{len(P)} points, {os.path.getsize(a.out) / 1e3:.0f} kB, x {P.min(0)} to {P.max(0)}, heights {h.min():.0f} to {h.max():.0f}")


if __name__ == "__main__":
    main()
