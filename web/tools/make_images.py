"""Copies the in-game screenshots the website shows into web/img/, resized for the web:
<name>.jpg (at most 1600 px wide) and <name>_s.jpg (800 px wide, for the grid).

Run from anywhere: python web/tools/make_images.py
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "beamng", "verifica", "screenshots")
OUT = os.path.join(ROOT, "web", "img")
FILES = ["ticino/ticino-lugano-lake.jpg"] + ["v3.6/v36-" + f + ".jpg" for f in [
    "bus-pastaauto", "driver-after-pura", "driver-bend-pura-road", "cross-bedigliora", "driver-rally-start",
    "driver-woods-purasca", "driver-above-magliaso", "cantonale-slopes-aerial",
]] + ["v3.3/v33-" + f + ".jpg" for f in [
    "ponte-tresa-lakefront", "caslano-flp-shop", "caslano-battello", "magliaso-flp", "agno-bank", "ponte-tresa-station",
    "castelrotto-hospital", "novaggio",
]] + ["v3.2/v32-" + f + ".jpg" for f in [
    "driver-cantonale-grass", "magliaso-bridge-truss", "da-renato", "shops-magliaso", "walls-pura", "signpost",
]] + ["v3.1.2/v312-" + f + ".jpg" for f in [
    "magliaso-aerial", "driver-meadow-magliaso", "verge-flowers", "driver-meadow-high", "driver-verge-magliaso",
    "driver-tresa-plain", "driver-meadow-west", "driver-meadow-southwest", "pura-aerial",
]] + ["v3.1.1/v311-" + f + ".jpg" for f in [
    "caslano-aerial", "driver-cantonale-agno", "driver-hairpin-step-fixed", "driver-cut-slope", "forest-grass",
    "hairpins-from-above", "driver-magliaso", "driver-caslano-lakefront", "ponte-tresa-bridge", "via-golf-underpass",
    "driver-breno", "driver-pura", "agno-aerial", "lake-ponte-tresa-aerial", "magliaso-aerial",
    "driver-alto-malcantone", "driver-agno-entry", "lane-after-90-bend-fixed",
]] + ["v3.1/" + f + ".jpg" for f in [
    "driver-magliaso-bridge", "driver-night-lamps", "bridge-magliaso-above", "roofs-coppi-village",
    "undergrowth-wood-edge", "lamps-night-village",
]] + ["v3.0/" + f + ".jpg" for f in ["overview-novaggio-miglieglia", "cockpit-penudria"]]


def save(im, path, width):
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(path, quality=80, optimize=True, progressive=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in FILES:
        im = Image.open(os.path.join(SRC, f)).convert("RGB")
        name = os.path.splitext(os.path.basename(f))[0]
        save(im, os.path.join(OUT, name + ".jpg"), 1600)
        save(im, os.path.join(OUT, name + "_s.jpg"), 800)
    print(len(FILES), "images in", OUT)


if __name__ == "__main__":
    main()
