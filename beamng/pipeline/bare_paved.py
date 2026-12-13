"""v3.2: no bare 'Asphalt' terrain blobs beside the houses (finish step).

michi's v3.1.2 nightly screenshots (2026-12-13): pale grey-white patches with ragged edges on the lawns round
houses, by the lake and the Tresa. They are the terrain layer Asphalt (survey class altro_rivestimento_duro, yards,
and strada_sentiero) where no mesh stands on it: yards the network cut away (network.LakeCut on the lake-level
ground, steep yards, yards under a removed building), so the ground shows the terrain's own asphalt texture, whose
base colour is the lightest of the level (166 sRGB), on the 1.5 m grid. 136 ha of the map are bare Asphalt; most of
it is the far ground of the towns the level does not build (Agno's lake front, the airport, Italy), where a grey
town plan seen from far is right. Near the built houses it reads as a stain.

Here every bare Asphalt vertex (no solid mesh on it or one square round it, as bare_concrete) that belongs to a
blob (it survives an opening of OPEN x OPEN vertices, so the terrain-only lanes and tracks stay) and lies within
NEAR m of a building mesh, and every shorter leftover piece there (under SHORT vertices across), takes the layer of the nearest vertex that is not paved (Asphalt, Concrete, Gravel): the
lawn, the garden, the meadow round it. Heights are not changed. Re-runnable (a second run finds nothing).

A finishing step of build_level.py (FINISH, after bare_concrete's neighbours); alone:
python build_level.py --finish bare_paved
"""
import json, os, time, zipfile
import numpy as np
from scipy import ndimage as ndi
import bng
import understory
import walls as pw
import bare_concrete
from config import LEVEL_NAME

ASPHALT = "Asphalt"
PAVED = ("Asphalt", "Concrete", "Gravel")
OPEN = 5            # vertices (7.5 m): blobs wider than this go, lanes narrower stay
RIM = 2             # vertices: the blob's ragged rim goes with it
NEAR = 40.0         # m from a building mesh
SHORT = 12          # vertices (18 m): shorter leftovers near the houses go too


def relabel(lay, names, covered, near):
    ai = names.index(ASPHALT)
    bare = (lay == ai) & ~covered
    blob = ndi.binary_opening(bare, np.ones((OPEN, OPEN), bool))
    blob = ndi.binary_dilation(blob, np.ones((2 * RIM + 1,) * 2, bool)) & bare & near
    # what is left near the houses: short pieces and specks (a lane or track runs on for longer than SHORT)
    rest = bare & ~blob & near
    lab, k = ndi.label(rest, np.ones((3, 3), bool))
    for i, sl in enumerate(ndi.find_objects(lab)):
        if max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) < SHORT:
            blob[sl] |= lab[sl] == i + 1
    out = np.array(lay)
    # the verge twins (no grass, beside the roads) are no source either: a lawn takes a lawn's layer
    paved = np.isin(lay, [i for i, m in enumerate(names) if m in PAVED or m.endswith(("Verge", "Edge"))])
    if blob.any():
        lab, _ = ndi.label(blob, np.ones((3, 3), bool))
        for sl in ndi.find_objects(lab):
            r0, r1 = max(sl[0].start - 64, 0), min(sl[0].stop + 64, lay.shape[0])
            c0, c1 = max(sl[1].start - 64, 0), min(sl[1].stop + 64, lay.shape[1])
            w = paved[r0:r1, c0:c1]
            if w.all():
                continue
            _, (ir, ic) = ndi.distance_transform_edt(w, return_indices=True)
            b = blob[r0:r1, c0:c1]
            sub = out[r0:r1, c0:c1]
            sub[b] = lay[r0:r1, c0:c1][ir[b], ic[b]]
    stats = {"bare_asphalt_vertices": int(bare.sum()), "bare_asphalt_ha": round(float(bare.sum()) * 2.25 / 1e4, 1),
             "relabelled": int((out != lay).sum()), "relabelled_ha": round(float((out != lay).sum()) * 2.25 / 1e4, 1)}
    return out, stats


def changes(zi, report=None):
    t0 = time.time()
    lv = f"levels/{LEVEL_NAME}"
    ter_name = f"{lv}/theTerrain.ter"
    data = zi.read(ter_name)
    n, q, lay, names = pw.read_ter(data)
    if ASPHALT not in names:
        return {}, {}
    cells = understory.face_cells(zi, lv, n, groups=bare_concrete.SOLID)
    covered = ndi.binary_dilation(pw.corners_of(cells), np.ones((3, 3), bool))
    del cells
    bc = pw.corners_of(understory.face_cells(zi, lv, n, groups=("buildings",)))
    near = ndi.distance_transform_edt(~bc) * understory.TER_SQUARE <= NEAR
    del bc
    print("bare_paved: meshes read (%.0f s)" % (time.time() - t0), flush=True)
    new_lay, stats = relabel(lay, names, covered, near)
    stats["became"] = {m: int(c) for m, c in zip(names, np.bincount(new_lay[lay != new_lay].ravel(),
                                                                     minlength=len(names))) if c}
    stats["seconds"] = round(time.time() - t0)
    print("bare_paved:", json.dumps(stats), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    if not stats["relabelled"]:
        return {}, stats
    tail = data[5 + 3 * n * n:]
    return {ter_name: data[:5 + 2 * n * n] + np.ascontiguousarray(new_lay).tobytes() + tail}, stats


def bare_paved_step(root, report=None):
    zi = bng.LevelFiles(root)
    new, _ = changes(zi, report)
    if not new:
        return 0
    with zi.writer() as zo:
        now = time.localtime()[:6]
        for i in zi.infolist():
            if i.filename in new:
                ni = zipfile.ZipInfo(i.filename, now)
                ni.compress_type, ni.external_attr = i.compress_type, i.external_attr
                zo.writestr(ni, new[i.filename])
            else:
                zo.writestr(i, zi.read(i), compress_type=i.compress_type)
    return 0
