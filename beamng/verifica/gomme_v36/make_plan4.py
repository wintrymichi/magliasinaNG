"""plan4.json of the fourth tyre test (2026-12-24): the twelve edges of the second one, in the same order (the car is turned by the
place's number), and six more of the first, once each at 50 degrees, with the ramps of 12 degrees and without.

python make_plan4.py PLAN1.json PLAN2.json PLAN4.json    then make_pack.py LEVELROOT PLAN4.json steps4/ramps.zip"""
import json
import sys

MORE = "p04 p10 p18 p21 p25 p31".split()

with open(sys.argv[1], encoding="utf-8") as f:
    one = json.load(f)
with open(sys.argv[2], encoding="utf-8") as f:
    two = json.load(f)
places = two["places"] + [p for p in one["places"] if p["name"] in MORE]
with open(sys.argv[3], "w", encoding="utf-8") as f:
    json.dump(dict(back=8.0, speeds=[50, 80], ramps=0, flat=[], flat_drifts=[], places=places, drifts=[50]), f, indent=0)
print(len(places), "places,", len(places) * 4, "throws")
