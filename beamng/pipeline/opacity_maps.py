"""Opacity maps for the cut-out materials that keep their alpha in the colour map (v3.3.1, thread "Sistemare le
palme con le foglie nere").

BeamNG's materials of version 1.5 take the opacity of an alpha-tested (or translucent) material from its
`opacityMap` alone: the alpha channel of `baseColorMap` is ignored. Every game material that cuts out leaves or
letters has an `_o.data` map beside its colour map, and so had this pipeline's own from v2 on (building openings,
signs, fences, far trees, islands). The windmill palms (palms.py, v2.4) and the hand-made buildings of v3.2/v3.3
(atlases with letters, rails, palm fronds, leaves) put the alpha into the colour PNG only: in the game every such
quad was drawn whole, the palm leaves as black squares (michi's screenshot, 2026-12-19), the fronds of the Albergo
Gardenia as green discs, the flower boxes and shop plants as boxes of leaves on black.

The finish step `opacity_maps` goes over every materials.json of the level: an alpha-tested material
with a colour map of the level that has an alpha channel, and no opacity map, gets one (`<texture>_o.data.png`, the
alpha as grey). A colour map that only cut-out materials use also gets the colour of its opaque pixels bled into the
clear ones, or the mip maps darken the edges of the leaves (palm_leaf_b was black around every blade). Only textures
and material files change: the step patches any built level (.dae or .cdae) and does nothing a second time.
Translucent materials (the glass of the hand-made stations) are left as they are: not seen in the game yet.

    python opacity_maps.py <root>      (the folder that holds levels/<name>)
"""
import glob, json, os, sys
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt


def _cut(m):
    return bool(m.get("alphaTest"))


def _write_png(path, im):
    """A new file (never through a hard link of a cp -al copy)."""
    if os.path.lexists(path):
        os.remove(path)
    im.save(path)


def _opacity_name(ref):
    d, f = ref.rsplit("/", 1)
    stem = f.rsplit(".", 1)[0]
    for suf in (".color", "_b"):
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
    return f"{d}/{stem}_o.data.png"


def opacity_maps_step(root, report=None):
    levels = glob.glob(os.path.join(root, "levels", "*"))
    files = sorted(f for lv in levels for f in glob.glob(os.path.join(lv, "**", "*materials.json"), recursive=True))
    mats = {}
    for f in files:
        try:
            mats[f] = json.load(open(f))
        except (ValueError, OSError) as e:
            print("opacity_maps: cannot read", f, e)
    # which colour maps are used by materials that are not cut out (their clear pixels must stay as they are)
    opaque_use = set()
    for d in mats.values():
        for m in d.values():
            if isinstance(m, dict) and not _cut(m):
                for st in m.get("Stages") or []:
                    if isinstance(st, dict) and st.get("baseColorMap"):
                        opaque_use.add(st["baseColorMap"])
    made, fixed, skipped, bled = {}, [], [], []
    for f, d in mats.items():
        changed = False
        for name, m in d.items():
            if not isinstance(m, dict) or not _cut(m):
                continue
            for st in m.get("Stages") or []:
                if not isinstance(st, dict):
                    continue
                ref = st.get("baseColorMap")
                if not ref or st.get("opacityMap") or not ref.startswith("/levels/"):
                    continue
                path = os.path.join(root, ref.lstrip("/"))
                if ref not in made:
                    if not os.path.exists(path) or not path.lower().endswith(".png"):
                        skipped.append([name, ref, "no png in the level"])
                        made[ref] = None
                        continue
                    im = Image.open(path)
                    if "A" not in im.getbands() and not (im.mode == "P" and "transparency" in im.info):
                        skipped.append([name, ref, "no alpha"])
                        made[ref] = None
                        continue
                    im = im.convert("RGBA")
                    a = np.asarray(im)[..., 3]
                    if a.min() == 255:
                        skipped.append([name, ref, "alpha all opaque"])
                        made[ref] = None
                        continue
                    oref = _opacity_name(ref)
                    _write_png(os.path.join(root, oref.lstrip("/")), Image.fromarray(a, "L"))
                    if ref not in opaque_use:
                        rgb = np.asarray(im)[..., :3]
                        clear = a < 128
                        if clear.any() and (~clear).any():
                            idx = distance_transform_edt(clear, return_distances=False, return_indices=True)
                            rgba = np.dstack([rgb[idx[0], idx[1]], a])
                            _write_png(path, Image.fromarray(rgba.astype(np.uint8), "RGBA"))
                            bled.append(ref)
                    made[ref] = oref
                if made[ref]:
                    st["opacityMap"] = made[ref]
                    fixed.append([name, ref])
                    changed = True
        if changed:
            json.dump(d, open(f + ".tmp", "w"), indent=1)
            os.replace(f + ".tmp", f)
    rep = {"materials_fixed": len(fixed), "opacity_maps": sum(1 for v in made.values() if v),
           "colour_maps_bled": len(bled), "fixed": fixed, "skipped": skipped}
    print(f"opacity_maps: {len(fixed)} materials, {rep['opacity_maps']} opacity maps, {len(bled)} colour maps bled, "
          f"{len(skipped)} skipped")
    if report:
        json.dump(rep, open(report, "w"), indent=1)
    return rep


if __name__ == "__main__":
    r = opacity_maps_step(sys.argv[1])
    for n, ref in r["fixed"]:
        print(" ", n, ref)
    for s in r["skipped"]:
        print("  skipped", *s)
