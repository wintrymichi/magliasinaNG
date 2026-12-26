"""Writes worker/src/routes.json, what the leaderboard server knows of the map's time trials, from the missions of a
built level or a released zip: gameplay/missions/magliaso_pura/timeTrial/<id>/{info.json, race.race.json}.

For each route: the name, the medal times, and the straight distance between consecutive checkpoints in the order
they are driven forwards (the reverse run drives them backwards). The server uses them to reject impossible splits.

    python make_routes.py <folder holding gameplay/missions/magliaso_pura/timeTrial>
    python make_routes.py ticino
Rerun it when races.py changes the routes (and deploy the worker again).

The second form reads the hill climbs and rally stages of the Ticino level, frozen in ../ticino/dati/missions/timeTrial (made
by ../ticino/races.py). Each form leaves the other's routes in routes.json as they are.
"""
import glob, json, math, os, sys

LEVEL = "magliaso_pura"
HERE = os.path.dirname(os.path.abspath(__file__))
TICINO = os.path.join(HERE, "..", "ticino", "dati", "missions", "timeTrial")
TICINO_ID = "1", "2"        # 1xx the hill climbs, 2xx the rally stages (ticino/races.py); 0xx are the Malcantone's


def main(root):
    ticino = root == "ticino"
    dst = os.path.join(HERE, "worker", "src", "routes.json")
    with open(dst, encoding="utf-8") as f:
        out = {k: v for k, v in json.load(f).items() if k.startswith(TICINO_ID) != ticino}
    folder = TICINO if ticino else os.path.join(root, "gameplay", "missions", LEVEL, "timeTrial")
    for d in sorted(glob.glob(os.path.join(folder, "*", ""))):
        rid = os.path.basename(os.path.dirname(d))
        race = json.load(open(os.path.join(d, "race.race.json"), encoding="utf-8"))
        info = json.load(open(os.path.join(d, "info.json"), encoding="utf-8"))
        nodes = sorted(race["pathnodes"], key=lambda n: n["oldId"])
        P = [n["pos"] for n in nodes]
        gaps = [round(math.dist(P[k], P[k + 1]), 1) for k in range(len(P) - 1)]
        mtd = info["missionTypeData"]
        out[rid] = {"name": race["name"], "checkpoints": len(P), "gaps_m": gaps,
                    "gold_s": mtd["goldTime"], "silver_s": mtd["silverTime"], "bronze_s": mtd["bronzeTime"],
                    "recover_penalty_s": mtd["recoverPenalty"], "reversible": bool(race["classification"]["reversible"])}
    json.dump(dict(sorted(out.items())), open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(dst, len(out), "routes")


if __name__ == "__main__":
    main(sys.argv[1])
