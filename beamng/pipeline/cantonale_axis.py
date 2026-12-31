"""The axis of the cantonal road Magliaso - Pura (Strada Cantonale), from OpenStreetMap (ODbL).

The corridor road surface (roadheight.py), the AI road `strada_cantonale` (ai_roads.py), the spawn points and the
hedges of understory.py follow one line. dati/cantonale_axis.json holds it: the centre lines of the ways WAYS of
OpenStreetMap put end to end, in local coordinates, from Magliaso to Pura. The width and the exact middle come from
the cadastral survey (road_profile.py).

    python cantonale_axis.py        writes dati/cantonale_axis.json from dati/osm_area.json.gz
"""
import json, os
import numpy as np

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dati")
AXIS = os.path.join(DATI, "cantonale_axis.json")
# (way, reversed), Magliaso to Pura
WAYS = ((468465853, 0), (466354549, 0), (34217074, 0), (1448468892, 0), (1384131673, 0), (466354545, 0), (38228581, 0),
        (816429250, 0), (816429251, 0), (466354543, 1), (1135998584, 1), (470828911, 1))
_cache = {}


def axis():
    """(n, 2) local points of the axis, Magliaso to Pura."""
    if "xy" not in _cache:
        with open(AXIS, encoding="utf-8") as f:
            _cache["xy"] = np.array(json.load(f)["xy"], np.float64)
    return _cache["xy"]


def join(lines, tol=1.0):
    """The lines (n, 2) end to end as one; ValueError where one does not begin where the last ends."""
    out = [np.asarray(lines[0], float)]
    for L in lines[1:]:
        L = np.asarray(L, float)
        gap = float(np.hypot(*(L[0] - out[-1][-1])))
        if gap > tol:
            raise ValueError(f"a gap of {gap:.1f} m in the axis")
        out.append(L[1:])
    return np.concatenate(out)


def main():
    import osm
    ways = {w["id"]: w for w in osm.load()[0]}
    lines = []
    for i, rev in WAYS:
        xy = np.asarray(ways[i]["xy"], float)
        lines.append(xy[::-1] if rev else xy)
    P = join(lines)
    with open(AXIS, "w", encoding="utf-8") as f:
        json.dump({"_about": "Axis of the Strada Cantonale Magliaso - Pura, local metres (cantonale_axis.py). "
                             "(c) OpenStreetMap contributors, ODbL 1.0", "ways": [i for i, _ in WAYS],
                   "xy": P.round(2).tolist()}, f)
    print("axis: %d points, %.0f m, from %s to %s" % (len(P), np.hypot(*np.diff(P, axis=0).T).sum(), P[0], P[-1]))


if __name__ == "__main__":
    main()
