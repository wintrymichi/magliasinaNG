"""Writes worker/src/routes.json, what the leaderboard server knows of the map's time trials, from the missions of a
built level or a released zip: gameplay/missions/magliaso_pura/timeTrial/<id>/{info.json, race.race.json}.

For each route: the name, the medal times, and the straight distance between consecutive checkpoints in the order
they are driven forwards (the reverse run drives them backwards). The server uses them to reject impossible splits.

    python make_routes.py <folder holding gameplay/missions/magliaso_pura/timeTrial>
Rerun it when races.py changes the routes (and deploy the worker again).
"""
import glob, json, math, os, sys

LEVEL = "magliaso_pura"


def main(root):
    out = {}
    for d in sorted(glob.glob(os.path.join(root, "gameplay", "missions", LEVEL, "timeTrial", "*", ""))):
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
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "worker", "src", "routes.json")
    json.dump(out, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(dst, len(out), "routes")


if __name__ == "__main__":
    main(sys.argv[1])
