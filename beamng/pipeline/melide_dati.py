"""The survey of the Swissminiatur at Melide for melide_parco.py: python melide_dati.py survey.npz osm.json ortho.jpg

In: the folder of the draft release foto-melide (foto_melide.yml): swissALTI3D / swissSURFACE3D at 0.5 m, the OSM extract
and the SWISSIMAGE crop. Out: dati/melide.npz (heights of the park in cm, the brightness of the orthophoto) and
dati/melide.json (fence, ponds, islets, miniature tracks, paths), all in level coordinates.
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from site_photos import local

DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati")
BOX = (6328, -4190, 6488, -4056)
SURVEY = (6120, -4390)                    # lower left corner of survey.npz
ORTHO = (6260, -4268, 6560, -3968)        # the box of ortho.jpg


def line(e):
    return [[round(float(c), 2) for c in local(q["lon"], q["lat"])] for q in e.get("geometry") or [] if q]


def joined(members, role):
    """The ways of a multipolygon put end to end into closed rings."""
    ways, rings = [line(m) for m in members if m["role"] == role], []
    while ways:
        r = ways.pop(0)
        while r[0] != r[-1]:
            k = next((i for i, w in enumerate(ways) if r[-1] in (w[0], w[-1])), None)
            if k is None:
                break
            w = ways.pop(k)
            r += (w if w[0] == r[-1] else w[::-1])[1:]
        rings.append(r)
    return rings


def main(survey, osm, ortho):
    s = np.load(survey)
    i, j = (BOX[1] - SURVEY[1]) * 2, (BOX[0] - SURVEY[0]) * 2
    n, m = (BOX[3] - BOX[1]) * 2, (BOX[2] - BOX[0]) * 2
    dtm = s["dtm"][i:i + n, j:j + m].astype(float)
    im = Image.open(ortho).convert("RGB")
    f = im.size[0] / (ORTHO[2] - ORTHO[0])
    im = im.crop([int(v * f) for v in (BOX[0] - ORTHO[0], ORTHO[3] - BOX[3], BOX[2] - ORTHO[0], ORTHO[3] - BOX[1])]).resize((m, n), Image.BOX)
    rgb = np.asarray(im)[::-1].astype(np.float32)
    lum = nd.gaussian_filter(rgb.mean(-1), 0.6)
    green = nd.gaussian_filter(rgb[..., 1] - (rgb[..., 0] + rgb[..., 2]) / 2, 0.6)
    np.savez_compressed(os.path.join(DATI, "melide.npz"), box=np.array(BOX), z0=np.array(260.0),
                        cm=np.round((dtm - 260) * 100).astype(np.uint16), lum=lum.astype(np.uint8), green=np.clip(green * 2 + 128, 0, 255).astype(np.uint8))
    E = json.load(open(osm, encoding="utf-8"))["elements"]
    out = {"_": "Swissminiatur, level coordinates. (c) OpenStreetMap contributors (ODbL); written by melide_dati.py", "tracks": [], "paths": []}
    for e in E:
        t = e.get("tags", {})
        if t.get("tourism") == "theme_park":
            out["fence"] = joined(e["members"], "outer")[0]
        elif e["type"] == "relation" and t == {"natural": "water", "type": "multipolygon"}:
            out["water"], out["islets"] = joined(e["members"], "outer")[0], joined(e["members"], "inner")
        elif e["type"] == "way" and (t.get("railway") == "miniature" or t.get("highway") in ("footway", "path")):
            P = np.array(line(e))
            c = P.mean(0)
            if BOX[0] < c[0] < BOX[2] and BOX[1] < c[1] < BOX[3]:
                if t.get("railway"):
                    out["tracks"].append({"p": P.tolist(), "bridge": "bridge" in t, "tunnel": "tunnel" in t, "gauge": t.get("gauge", "")})
                else:
                    out["paths"].append(P.tolist())
    json.dump(out, open(os.path.join(DATI, "melide.json"), "w", encoding="utf-8"), separators=(",", ":"))
    print({k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main(*sys.argv[1:4])
