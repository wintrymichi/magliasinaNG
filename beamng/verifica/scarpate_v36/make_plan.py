"""plan.json of the in-game test of the slopes (2026-12-24): where to look, where to drive, where to fly.

python make_plan.py LEVELROOT [plan.json]   (LEVELROOT: a folder that holds levels/magliaso_pura, with its stream/races.json)

- s1-s6: the cameras of michi's six screenshots of v3.5 (found again from the pictures: eye, yaw from north, pitch);
- g01-g12: from the driver's seat along the time trial Magliaso-Pura; b01-b12: random steep banks beside a road, chosen
  once (seed 1) among those that had a terrain skin steeper than 53 degrees;
- ground: points of the old skin, where the collision, what is drawn and the terrain are compared;
- drive: the AI from Pura up the road where michi saw the triangles; flights: the lap of the "pari" bench of the Ticino
  (Manno, Agno, Magliaso) and the time trial's road."""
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


def main(root, dst, old_skin=None):
    with open(os.path.join(root, "levels/magliaso_pura/stream/races.json"), encoding="utf-8") as f:
        line = np.array(next(v for k, v in json.load(f)["races"].items() if "Magliaso_Pura" in k)["line"], float)
    shots = [dict(name=k, eye=v[:3], yaw=v[3], pitch=v[4], fov=60) for k, v in SCREENSHOTS.items()]
    for k, i in enumerate(np.linspace(6, len(line) - 4, 12).astype(int)):
        d = line[i + 1] - line[i]
        shots.append(dict(name="g%02d" % (k + 1), eye=np.round(line[i] + [0, 0, 1.4], 2).tolist(), fov=65,
                          yaw=round(float(np.degrees(np.arctan2(d[0], d[1])) % 360), 1),
                          pitch=round(float(np.degrees(np.arctan2(d[2], np.hypot(*d[:2])))) - 3, 1)))
    for k, r in enumerate(BANKS.splitlines()):
        x, y, z, yaw, pitch = map(float, r.split())
        shots.append(dict(name="b%02d" % (k + 1), eye=[x, y, z], yaw=yaw, pitch=pitch, fov=65))
    pura = int(np.argmin(np.hypot(line[:, 0] - 30, line[:, 1] + 680)))
    plan = dict(sky=dict(year=2026, month=7, day=15, time=(15.0 - 12.0) / 24.0, utcOffset=2), settle=12, shots=shots,
                ground=json.load(open(old_skin)) if old_skin else [],
                drive={"from": line[pura].tolist(), "toward": line[pura + 1].tolist(), "seconds": 150, "aggression": 0.5},
                flights=[dict(name="giro_manno_magliaso", speed=33, seconds=205, up=2,
                              points=[[3820, 4834], [2473, 728], [1530, -888], [689, -1040]]),
                         dict(name="salita_pura", speed=20, seconds=185, up=1.5, points=line.tolist())])
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(plan, f, separators=(",", ":"))
    print(len(shots), "pictures,", len(plan["ground"]), "ground points, drive from", plan["drive"]["from"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
