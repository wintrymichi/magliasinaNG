"""plan.json of the in-game test of the slopes (2026-12-24): where to look, where to drive, where to fly.

python make_plan.py LEVELROOT plan.json [OLD]   (LEVELROOT: a folder that holds levels/magliaso_pura, with its
stream/races.json; OLD: an earlier plan.json, whose ground points are kept)

- s1-s6: the cameras of michi's six screenshots of v3.5 (found again from the pictures: eye, yaw from north, pitch);
- g01-g12: from the driver's seat along the time trial Magliaso-Pura; b01-b12: random steep banks beside a road, chosen
  once (seed 1) among those that had a terrain skin steeper than 53 degrees;
- c1-c4: close to a steep bank, c3 and c4 where most of the eight drawings of bank_ground meet; r1, r2: the guard rails of
  rails_fix; x1, x2: the cross of Bedigliora, its give-way line and ZONA 30; m1, m2: the lay-by below Pura and a junction with
  the lines of straight_lines; l1, l2: lines that lay badly in its first version; t1, t2: the rows of
  triangles and the hole in the road after Pura (road_steps); e1-e3: bites in the asphalt that edge_bites
  fills; p2a-p5b: from the driver's seat at 1/3 and 2/3 of the other time trials, p5 the start of
  the rally stage;
- ground: points of the old skin, where the collision, what is drawn and the terrain are compared;
- short: what `kit.ps1 run ... -Short` takes of all this (michi, 14:40Z: "c'e' 3 ore di test?? sei pazzo"). The session with the
  first zip had SESSION, the flight and the drive from point 65 on (after the village of Pura; at the start of the time trial the
  AI ran into the board of a building site), 13 minutes: the drive ended at the hairpin (-207, -220), docs/problemi_noti.md row
  2. The check of the last zip has LAST and the drive from point 148 on: after the hairpins, over the hole and the triangles;
- bus: where the yellow bus (pasta_bus) stands for its four pictures, an open place by the fuel station of Magliaso;
- drive: the AI along the whole time trial Magliaso-Pura, where michi saw the triangles (the first test let it go at Pura
  against a wall); flights: the lap of the "pari" bench of the Ticino (Manno, Agno, Magliaso) and the time trial's road."""
import json, os, sys
import numpy as np

SCREENSHOTS = {
    "s1": (553.38, -959.06, 354.98, 238.4, -9.23), "s2": (-147.938, -172.828, 437.57, 347.936, -21.651),
    "s3": (-159.624, -111.384, 455.531, 258.777, -19.358), "s4": (-302.196, 14.128, 483.623, 8.112, -22.928),
    "s5": (3499.618, 5124.723, 421.833, 263.443, -34.663), "s6": (3414.142, 5153.789, 450.352, 308.761, -35.734),
    "s5_vicino": (3491.0, 5128.0, 414.0, 262.0, -28.0)}
BANKS = """991.09 -436.31 399.84 89.7 -26.1
2631.61 4193.05 606.74 231.4 4.7
-2253.58 1226.97 644.89 331.9 5.2
-430.01 1738.66 706.96 174.7 6.1
2183.00 2200.00 463.20 326.5 10.5
806.98 4425.22 647.67 201.2 12.4
-1537.30 1952.25 638.93 271.5 -18.9
3040.75 3357.11 393.54 149.0 16.7
2984.96 3708.07 470.45 91.5 -19.7
1971.03 3025.83 640.88 304.9 0.2
1004.20 5733.53 722.75 166.6 -14.2
1883.91 1093.97 446.90 186.6 -7.2"""


# eye, the point it looks at
PLACES = {
    "c1": (-194.6, -107.9, 442.0, -200.5, -104.5, 442.6), "c2": (-667.5, 517.5, 507.3, -674.5, 513.6, 509.0),
    "c3": (-731.3, 580.0, 511.9, -736.5, 576.0, 512.8), "c4": (-1035.1, 3906.9, 719.7, -1045.5, 3901.5, 720.3),
    "r1": (651.6, -1001.5, 322.2, 649.6, -1021.0, 322.3), "r2": (-727.4, 693.0, 517.4, -722.3, 711.0, 516.9),
    "x1": (-1766.5, 1774.0, 575.7, -1779.3, 1773.0, 575.0), "x2": (-1784.5, 1784.5, 576.1, -1780.3, 1766.0, 574.0),
    "m1": (-189.8, -114.5, 440.6, -200.0, -96.0, 440.6), "m2": (-749.7, 1034.4, 535.4, -757.3, 1055.0, 534.6),
    "l1": (-1967.6, -1076.5, 276.0, -1973.9, -1057.5, 274.3), "l2": (-271.7, -6.6, 451.6, -288.9, 4.0, 451.6),
    "e1": (1970.6, 3028.1, 640.6, 1958.7, 3025.0, 637.3), "e2": (-656.8, 518.6, 506.0, -667.3, 516.0, 504.6),
    "e3": (2627.2, 4176.3, 607.4, 2627.5, 4189.0, 605.0),
    "t1": (-702.4, 953.0, 531.6, -692.5, 933.0, 529.1), "t2": (-732.8, 613.6, 513.4, -740.0, 601.5, 511.0)}


def look(eye, at):
    d = np.subtract(at, eye)
    return dict(eye=np.round(eye, 2).tolist(), yaw=round(float(np.degrees(np.arctan2(d[0], d[1])) % 360), 1),
                pitch=round(float(np.degrees(np.arctan2(d[2], np.hypot(*d[:2])))), 1), fov=65)


SESSION = "s1 s2 s4 s5 s6 t1 t2 c1 r1 x1 m1 l1 e1 e3 b02 p5".split()
LAST = "t1 t2 e1 e3 s1 s5 l1".split()


def seat(line, i):
    """From the driver's seat at point i of a line, 3 degrees down."""
    s = look(line[i] + [0, 0, 1.4], line[i + 1] + [0, 0, 1.4])
    return {**s, "pitch": round(s["pitch"] - 3, 1)}


def main(root, dst, old=None):
    with open(os.path.join(root, "levels/magliaso_pura/stream/races.json"), encoding="utf-8") as f:
        lines = [np.array(v["line"], float) for k, v in sorted(json.load(f)["races"].items())]       # 001-..., 002-...
    line = lines[0]
    shots = [dict(name=k, eye=v[:3], yaw=v[3], pitch=v[4], fov=60) for k, v in SCREENSHOTS.items()]
    shots += [dict(name="g%02d" % (k + 1), **seat(line, i)) for k, i in enumerate(np.linspace(6, len(line) - 4, 12).astype(int))]
    for k, r in enumerate(BANKS.splitlines()):
        x, y, z, yaw, pitch = map(float, r.split())
        shots.append(dict(name="b%02d" % (k + 1), eye=[x, y, z], yaw=yaw, pitch=pitch, fov=65))
    shots += [dict(name=k, **look(v[:3], v[3:])) for k, v in PLACES.items()]
    for k, li in enumerate(lines[1:], 2):
        shots += [dict(name=f"p{k}{c}", **seat(li, len(li) * j // 3)) for j, c in ((1, "a"), (2, "b"))]
    shots.append(dict(name="p5", **seat(lines[4], 1)))
    ground = json.load(open(old, encoding="utf-8"))["ground"] if old else []
    short = dict(shots=LAST, flight="giro_manno_magliaso", drive_from=148)
    assert set(short["shots"]) <= {s["name"] for s in shots}
    plan = dict(sky=dict(year=2026, month=7, day=15, time=(15.0 - 12.0) / 24.0, utcOffset=2), settle=12, short=short, shots=shots,
                ground=ground, bus=dict(at=[668.3, -1337.3, 294.8], yaw=206.6), drive=dict(line=line[2:].tolist(), kmh=50, seconds=480),
                flights=[dict(name="giro_manno_magliaso", speed=33, seconds=205, up=2,
                              points=[[3820, 4834], [2473, 728], [1530, -888], [689, -1040]]),
                         dict(name="salita_pura", speed=20, seconds=185, up=1.5, points=line.tolist())])
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(plan, f, separators=(",", ":"))
    print(len(shots), "pictures,", len(ground), "ground points, drive from", line[2].tolist())


if __name__ == "__main__":
    main(*sys.argv[1:4])
