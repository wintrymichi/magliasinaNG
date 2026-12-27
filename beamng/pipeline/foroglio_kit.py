"""What the hand-made pieces of Foroglio share (2026-12-27, michi: "vai falli tutti", number 12 of the second list; step "foroglio"):
the frame of the village, its stones (dry walls of gneiss, roofs of slabs, whitewash, old logs: the pictures of mogno_kit.py, greyer),
the setts of the square, the signs, the fresco of the oratory.

The frame: u = level x + 25540 (east), v = level y - 42060 (north), z absolute. Every picture is drawn by code; the photos looked at
are named in docs/foroglio_foto.md.
"""
import airolo_kit as ak
import bng
import cadenazzo_kit as cz
import gottardo_kit as gk
import mogno_case as mh
import mogno_kit as mk
import numpy as np
from airolo import Pictures, finestre, pack
from breno import SERIF
from config import LEVEL_NAME
from mogno_kit import ASSI, CALCE, FULL, LASTRE, MURO, PIODE, TRONCHI
from PIL import Image, ImageDraw, ImageFilter

GROUP = "foroglio"
PAESE = ak.Paese((-25540.0, 42060.0), "foroglio_case.json")
FRAME, ORIGIN = PAESE.frame, PAESE.origin
SETTS = "mp_kit_selciato"
mk.SIZE[SETTS] = (3.0, 3.0)
gk.TILE[SETTS], gk.MEAN[SETTS] = 3.0, FULL
KEPT = ("lastre", "tronchi", "calce", "muro", "piode")            # what the village has of Mogno's stones
GNEISS = (226, 225, 222)                                          # vertex colour of the dry walls
SIGNS = {"ins_froda": "LE FRODE", "ins_risto": "RISTORANTE LE FRODE"}          # the restaurant under another name


def selciato(rng, n=1024):
    """3 m of small setts of gneiss, laid in rows."""
    ids, edge = mk.bricks(rng, n, n, [34] * 29 + [38], [44] * 30, 5.0, 0.25)
    v = (138 + 11 * rng.normal(0, 1, ids.max() + 1)[ids] + mk.cloud(rng, n, 1.2, 5) + mk.cloud(rng, n, 60, 6)) * (0.62 + 0.38 * edge)
    return mk.picture(v, 1.0), mk.normal(edge * 4 + mk.cloud(rng, n, 5, 0.6), 0.7)


def affresco(rng, w=420, h=300):
    """The painting over the door of the oratory, faded: the Madonna with two saints under a round heaven."""
    from lavertezzo import figure, soft
    im = soft(rng, w, h, [(196, 178, 146), (182, 168, 148), (206, 176, 132), (168, 160, 150)])
    k = ImageDraw.Draw(im)
    k.ellipse([w * 0.3, h * 0.04, w * 0.7, h * 0.6], fill=(214, 184, 118))
    figure(k, w * 0.5, h * 0.28, h * 0.62, (142, 74, 66), (74, 92, 124))
    figure(k, w * 0.2, h * 0.38, h * 0.56, (120, 98, 72), (160, 140, 110))
    figure(k, w * 0.8, h * 0.38, h * 0.56, (150, 128, 96), (110, 100, 96))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(2.4)), float) + rng.normal(0, 6, (h, w, 1))
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
    ImageDraw.Draw(im).rectangle([0, 0, w - 1, h - 1], outline=(148, 112, 84, 255), width=12)
    return im


def tavola(rng):
    """The slate with the menu before the restaurant."""
    im = Image.new("RGBA", (260, 360), (46, 48, 48, 255))
    k = ImageDraw.Draw(im)
    k.rectangle([0, 0, 259, 359], outline=(120, 84, 54, 255), width=14)
    im.alpha_composite(cz.testo("OGGI\npolenta\ne formaggio", 220, 190, (0, 0, 0, 0), (232, 230, 220, 255), 36, SERIF), (20, 30))
    for y in range(240, 330, 22):
        k.line([(40, y), (int(rng.integers(150, 216)), y)], fill=(206, 204, 196, 255), width=4)
    return im


def textures():
    rng = np.random.default_rng(1012)
    P = Pictures()
    finestre(P, rng)
    mh.pictures(P, rng)
    P.put("affresco", affresco(rng))
    P.put("ins_froda", cz.testo(SIGNS["ins_froda"], 460, 110, (92, 62, 42, 255), (240, 230, 206, 255), 66, SERIF, border=(60, 40, 28, 255)))
    P.put("ins_risto", cz.testo(SIGNS["ins_risto"], 900, 110, (0, 0, 0, 0), (74, 44, 32, 255), 62, SERIF, spacing=3))
    P.put("lavagna", tavola(rng))
    A, _ = pack(P)
    return files_of(A, rng), A


def files_of(A, rng):
    out = gk.files_of(A, rng)
    out.pop("scaglie")
    for k, f in (("lastre", mk.lastre), ("tronchi", mk.tronchi), ("calce", mk.calce), ("muro", mk.grey_muro), ("piode", mk.piode), ("selciato", selciato)):
        out[k], out[k + "_nm.normal"] = f(rng)
    out["assi"] = mk.assi(rng)
    return out


def materials(group, rel):
    names = {f"mp_{group}_{k}" for k in (*KEPT, "assi")} | {x["name"] for x in gk.materials(group, rel) if not x["name"].endswith("_scaglie")}
    t = lambda k: f"/levels/{LEVEL_NAME}/{rel}/t_{group}_{k}.png"
    return [x for x in mk.materials(group, rel) if x["name"] in names] + [
        bng.material(f"mp_{group}_selciato", color_map=t("selciato"), normal_map=t("selciato_nm.normal"), roughness=0.85, vert_color=True, ground_type="COBBLESTONE")]


__all__ = ["ASSI", "CALCE", "FRAME", "FULL", "GNEISS", "GROUP", "LASTRE", "MURO", "ORIGIN", "PAESE", "PIODE", "SETTS", "TRONCHI", "files_of", "materials", "textures"]
