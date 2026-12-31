"""The hill climbs and rally stages of the BeamNG map, for the Godot game: the same roads, starts, checkpoints and medal times.

Nothing is worked out a second time. The sources are the frozen missions BeamNG plays (`beamng/dati/missions` for the Malcantone,
`beamng/ticino/dati/missions/timeTrial` for the rest), the line of the road (`beamng/ticino/dati/race_lines.json`) and the
catalogue (`beamng/ticino/dati/races.json`). A new or changed mission comes to Godot by running this again.

    python -m shared.races            writes godot/game/race/races.json
    python -m shared.races --check    says whether that file still fits the missions (tests/test_races.py does it too)

The file: `races`, in the catalogue's order, each with
  start   {"tile": [cx, cy], "p": [x, y, z], "yaw": rad}: where the car stands, as a spawn of a package (godot/FORMAT.md)
  gates   [{"tile", "p", "yaw", "r", "s"}]: start line, checkpoints, finish; yaw looks the way of the race, r is half the
          width in metres, s the metres driven up to it. Laps are written out one after the other
  line    [x, n, x, n, ...] whole metres east and north of the corner of tile 0_0: the road from the start to the finish
  heights 60 heights at the same distance from each other, start to finish
  bends   [[s, length, degrees (+ to the right), smallest radius], ...] metres
  tiles   ["cx_cy", ...] every tile the road crosses: without them it cannot be driven
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "godot" / "game" / "race" / "races.json"
LOCAL = ROOT / "beamng" / "dati" / "missions"
TICINO = ROOT / "beamng" / "ticino" / "dati"
ORIGIN = (-7230.0, -4731.0)      # of the Ticino level: `origin` in every package's manifest
TILE = 384.0
MEDALS = (("gold", "goldTime"), ("silver", "silverTime"), ("bronze", "bronzeTime"))
STEP = 2.0                       # m, the line while looking for bends
SMOOTH = 7.0                     # m: the line's points are whole metres
BEND = 1 / 110.0                 # 1/m: straighter than this is no bend
BEND_DEG = 22.0                  # a bend turns at least this much


def place(pos, forward):
    """A BeamNG position and direction as a place of the game."""
    x, y = pos[0] - ORIGIN[0], pos[1] - ORIGIN[1]
    cx, cy = math.floor(x / TILE), math.floor(y / TILE)
    return {"tile": [cx, cy], "p": [round(x - cx * TILE, 3), round(pos[2], 3), round(-(y - cy * TILE), 3)],
            "yaw": round(math.atan2(-forward[0], forward[1]), 4)}


def start_forward(rot):
    """The game turns a car by the inverse of the mission's quaternion (docs/lezioni/gare_e_classifiche.md)."""
    _, _, z, w = rot
    return 2 * z * w, 1 - 2 * z * z


def along(line):
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])


def gate_distances(line, s, gates):
    """Metres along the line of each gate, each one after the one before it (a road can pass a place twice)."""
    out, last = [], 0.0
    a, d = line[:-1], np.diff(line, axis=0)
    n = np.maximum((d ** 2).sum(1), 1e-9)
    for g in gates:
        t = np.clip(((g - a) * d).sum(1) / n, 0, 1)
        at = s[:-1] + t * np.sqrt(n)
        off = np.hypot(*(a + d * t[:, None] - g).T)
        ok = np.flatnonzero((off < 8.0) & (at > last + 1.0))
        if not len(ok):
            raise ValueError(f"no road under the gate at {g} after {last:.0f} m")
        # the first pass of the road, at its nearest point
        first = ok[(at[ok] < at[ok[0]] + 40.0)]
        last = float(at[first[np.argmin(off[first])]])
        out.append(last)
    return out


def bends(line):
    s = along(line)
    t = np.arange(0.0, s[-1], STEP)
    p = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
    w = int(3 * SMOOTH / STEP)
    kernel = np.exp(-0.5 * (np.arange(-w, w + 1) * STEP / SMOOTH) ** 2)
    kernel /= kernel.sum()
    pad = np.pad(p, ((w, w), (0, 0)), mode="edge")
    p = np.stack([np.convolve(pad[:, k], kernel, "valid") for k in (0, 1)], 1)
    d = np.gradient(p, STEP, axis=0)
    h = np.unwrap(np.arctan2(d[:, 0], d[:, 1]))              # bearing, + to the right
    k = np.gradient(h, STEP)
    out, i = [], 0
    while i < len(k):
        if abs(k[i]) < BEND:
            i += 1
            continue
        j = i
        while j < len(k) and k[j] * k[i] > 0 and abs(k[j]) >= BEND:
            j += 1
        turn = math.degrees(k[i:j].sum() * STEP)
        if abs(turn) >= BEND_DEG:
            out.append([round(t[i]), round((j - i) * STEP), round(turn), round(1 / abs(k[i:j]).max())])
        i = j
    return out


def one(entry, line):
    rid = entry["id"]
    folder = LOCAL / rid if (LOCAL / rid).is_dir() else TICINO / "missions" / "timeTrial" / rid
    race = json.loads((folder / "race.race.json").read_text(encoding="utf-8"))
    info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    nodes = {n["oldId"]: n for n in race["pathnodes"]}
    order = [race["startNode"]] + [g["to"] for g in race["segments"]]
    gates = [nodes[i] for i in order]
    first = race["startPositions"][0]
    line = np.array(line, float)
    if np.hypot(*(line[0] - first["pos"][:2])) > 2.0:
        line = np.vstack([first["pos"][:2], line])
    length = entry["length_m"]
    lap = line
    while along(line)[-1] < length * 0.9 and entry["laps"] > 1:
        line = np.vstack([line, lap[1:]])
    s = along(line)
    at = gate_distances(line, s, [np.array(g["pos"][:2]) for g in gates])
    # nothing is driven after the finish
    end = min(at[-1] + 60.0, s[-1])
    keep = s < end
    line = np.vstack([line[keep], [np.interp(end, s, line[:, k]) for k in (0, 1)]])
    t = info["missionTypeData"]
    out = {"id": rid, "kind": entry["kind"], "name": entry["name"], "text": info["description"],
           "length": length, "climb": entry["climb_m"], "from": entry["from_m"], "to": entry["to_m"], "laps": entry["laps"]}
    out.update({k: t[v] for k, v in MEDALS})
    out["start"] = place(first["pos"], start_forward(first["rot"]))
    out["gates"] = [dict(place(g["pos"], g["normal"]), r=round(g["radius"], 1), s=round(a, 1)) for g, a in zip(gates, at)]
    out["line"] = [int(v) for v in np.round(line - ORIGIN).astype(int).ravel()]
    out["heights"] = entry["profile"]
    out["bends"] = [b for b in bends(line) if b[0] < at[-1]]
    fine = np.arange(0.0, along(line)[-1], 5.0)
    q = np.stack([np.interp(fine, along(line), line[:, k]) for k in (0, 1)], 1) - ORIGIN
    out["tiles"] = [f"{a}_{b}" for a, b in sorted({(int(a), int(b)) for a, b in np.floor(q / TILE)})]
    return out


def make():
    lines = json.loads((TICINO / "race_lines.json").read_text(encoding="utf-8"))["races"]
    entries = json.loads((TICINO / "races.json").read_text(encoding="utf-8"))["races"]
    return {"version": 1, "races": [one(e, lines[e["id"]]["line"]) for e in entries]}


def text(data):
    rows = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in data["races"])
    return '{"version": %d, "races": [\n%s\n]}\n' % (data["version"], rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="write nothing, fail when the game's file is not up to date")
    a = ap.parse_args(argv)
    new = text(make())
    if a.check:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == new
        print("races.json fits the missions" if ok else "races.json is out of date: python -m shared.races")
        return 0 if ok else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(new, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {new.count(chr(10)) - 2} races, {len(new) / 1000:.0f} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
