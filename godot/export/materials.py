"""BeamNG's materials as the package's materials.json, with the licence gate.

Nothing of the game goes out. shared/asset_map.json (made by hand, godot/CREDITS.md) says what may:
  materials {BeamNG name or pattern: package material}   replaces the material whole
  textures  {level path or pattern: {licence, source}}   one of the pipeline's own textures that may be used again
  shapes    {forest type or shape path: {mesh, ...}}     a free mesh for a shape of the game
Its files lie in the folder shared/assets/make.py fills (--assets). Whatever it does not name is not cleared: the material
keeps a flat colour, never a file. origins says for each picture where it comes from (shared/assets/check.py reads it)."""
import fnmatch
import hashlib
import json
import os
import re

import numpy as np
from PIL import Image

import tdm

OWN = "/levels/ticino/"
PIPELINE = {"licence": "CC BY-NC 4.0", "source": "MagliasinaNG pipeline: a flat colour, no file"}
# colours (sRGB) standing in for the game's textures; the material's own factor multiplies them
STAND_IN = (("asphalt", (0.40, 0.40, 0.40)), ("cobble", (0.52, 0.50, 0.47)), ("curb", (0.64, 0.63, 0.60)),
            ("concrete", (0.62, 0.61, 0.58)), ("grass", (0.36, 0.42, 0.22)), ("", (0.55, 0.55, 0.53)))
# what lies on a road, from the lowest to the highest (road_wear.py, sterrata, markings_net.py): the order they are drawn in
LAYERS = ("mp_sterrata", "mp_wear_blotch", "mp_wear_age", "mp_wear_patch", "mp_wear_variation", "mp_wear_cracks", "mp_wear_track|mp_aeroporto_gomma",
          "mp_wear_edge", "mp_wear_frayed", "mp_wear_seam", "mp_wear_joint", "mp_wear_drain_grate", "mp_wear_drain_cover",
          r"mp_\w*paint(_|$)|mp_aeroporto_vernice")
SEE_THROUGH = re.compile(r"chainlink")          # without its cut-out texture it would be a solid wall


def decal_order(name):
    """1, 2... for a material that lies on another surface, 0 for any other (glass and water are see-through, but no paint)."""
    return next((i for i, p in enumerate(LAYERS, 1) if re.match(p, name)), 0)


def save_picture(job):
    """One picture in a worker: (function, its source files or None, file to write)."""
    make, paths, out = job
    make(*[Image.open(p) if p else None for p in paths]).save(out + ".new", "PNG", compress_level=3)
    os.replace(out + ".new", out)


def to_srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def colour(im, opacity):
    """A colour picture, the separate opacity map in its alpha."""
    im = im.convert("RGBA")
    if opacity:
        im.putalpha(opacity.convert("L").resize(im.size))
    return im if im.getextrema()[3][0] < 255 else im.convert("RGB")


def normal(im):
    """A normal map with its blue channel: the level's two channel ones (BC5) read as 0 there. Green is up in both."""
    a = np.asarray(im.convert("RGB"))
    xy = a[..., :2].astype("f4") / 127.5 - 1
    z = np.sqrt(np.clip(1 - (xy ** 2).sum(2), 0, 1))
    return Image.fromarray(np.dstack([a[..., :2], np.round(z * 127.5 + 127.5).astype("u1")]))


def orm(rough, ao):
    """Occlusion, roughness, metal (all of it: the factor says how much) in one picture."""
    size = (rough or ao).size
    one = Image.new("L", size, 255)
    return Image.merge("RGB", [ao.convert("L").resize(size) if ao else one, rough.convert("L") if rough else one, one])


class Gate:
    def __init__(self, path=None):
        d = json.load(open(path, encoding="utf-8")) if path and os.path.exists(path) else {}
        self.tables = {k: d.get(k, {}) for k in ("materials", "textures", "shapes")}

    def get(self, table, name):
        t = self.tables[table]
        if name in t:
            return t[name]
        return next((v for k, v in sorted(t.items()) if any(c in k for c in "*?[") and fnmatch.fnmatchcase(name, k)), None)

    def texture(self, path):
        """The texture's entry, or None: not cleared, or not one of the level's own whatever the map says."""
        e = self.get("textures", path) if path.startswith(OWN) else None
        return e if e and e.get("licence") and e.get("source") else None


class Materials:
    def __init__(self, defs, find, gate, w, assets=None):
        """find: level path -> file; w: export_zone.Writer; assets: the folder of the free files."""
        self.defs, self.find, self.gate, self.w, self.assets = defs, find, gate, w, assets
        self.done, self.colour, self.withheld, self.missing, self.origins, self.digest, self.jobs = {}, {}, set(), set(), {}, {}, []

    def mean(self, path):
        """Mean colour (sRGB) of an own texture, weighted with its alpha."""
        if path not in self.colour:
            f = self.find(path)
            a = None if f is None else np.asarray(Image.open(f).convert("RGBA").resize((32, 32), Image.BOX), float) / 255
            if a is None or a[..., 3].sum() < 1e-3:
                self.colour[path] = None
            else:
                self.colour[path] = to_srgb((to_linear(a[..., :3]) * a[..., 3:]).sum((0, 1)) / a[..., 3].sum())
        return self.colour[path]

    def sha(self, path):
        if path not in self.digest:
            with open(self.find(path), "rb") as f:
                self.digest[path] = hashlib.sha256(f.read()).hexdigest()
        return self.digest[path]

    def picture(self, make, *paths):
        """One of the level's own pictures as PNG. Its name holds the hash of the files it is made of: made once, and again when
        they change. Only noted here (jobs): export_zone has them drawn by several workers at the end."""
        have = [p for p in paths if p]
        name = "textures/%s_%s.png" % (re.sub(r"\W+", "_", os.path.basename(have[0]).split(".")[0]),
                                       hashlib.sha256(" ".join([make.__name__] + [self.sha(p) if p else "-" for p in paths]).encode()).hexdigest()[:8])
        self.origins[name] = have[0]
        if name not in self.w.named:
            self.w.named.add(name)
            p = os.path.join(self.w.out, name)
            if not os.path.exists(p):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                self.jobs.append((make, [self.find(q) if q else None for q in paths], p))
                self.w.changed.append(name)
        return name

    def free(self, rel):
        """A file of the free assets, as it is."""
        p = os.path.join(self.assets or "", rel)
        if not self.assets or not os.path.exists(p):
            raise SystemExit(f"{rel} of shared/asset_map.json is not there: python shared/assets/make.py FOLDER, then --assets FOLDER")
        with open(p, "rb") as f:
            return f.read()

    def given(self, name, base=None):
        """The material the asset map gives for name, its pictures in the package; None when it names none."""
        e = self.gate.get("materials", name)
        if e is None:
            return None
        m = {**(base or {}), **e, "decal_order": decal_order(name)}
        for k in ("albedo", "normal", "orm"):
            f = e.get(k)
            if f and f.startswith(OWN):
                if not self.gate.texture(f) or not self.find(f):
                    raise SystemExit(f"shared/asset_map.json, {name}: {f} is not cleared or not in the level")
                m[k] = self.picture(normal if k == "normal" else colour, *[f] if k == "normal" else [f, None])
            elif f:
                m[k] = "textures/" + os.path.basename(f)
                if m[k] not in self.origins:
                    self.origins[m[k]] = f
                    self.w.write(m[k], self.free(f))
        return m

    def free_mesh(self, rel):
        """The bytes of a free mesh; its materials join the package."""
        b = self.free(rel)
        for name in {s["material"] for lod in tdm.decode(b)["lods"] for s in lod["surfaces"]} - set(self.done):
            self.done[name] = self.given(name)
            if self.done[name] is None:
                raise SystemExit(f"{rel}: shared/asset_map.json has no material {name}")
        return b

    def use(self, name):
        """(package material name or None: not drawn, uses vertex colours)."""
        if name not in self.done:
            self.done[name] = self.make(name)
        m = self.done[name]
        return (None, False) if m is None else (name, m["vertex_color"])

    def make(self, name):
        v = self.defs.get(name)
        if v is None:
            self.missing.add(name)
            v = {"Stages": [{}]}
        st = v["Stages"][0]
        m = {"color": [1, 1, 1, 1], "albedo": None, "normal": None, "orm": None, "roughness": float(st.get("roughnessFactor", 0.9)),
             "metallic": float(st.get("metallicFactor", 0.0)), "alpha": "opaque", "cutoff": 0.5, "two_sided": bool(v.get("doubleSided")),
             "vertex_color": bool(st.get("vertColor")), "uv_scale": [1, 1], "world_m": None, "decal_order": decal_order(name),
             "ground": v.get("groundType", "default").upper() if v.get("groundType") else "default", **PIPELINE}
        given = self.given(name, m)
        if given:
            return given
        tex, opacity = st.get("baseColorMap"), st.get("opacityMap")
        blend, cut = bool(v.get("translucent")), bool(v.get("alphaTest"))
        factor = np.asarray(st.get("baseColorFactor", [1, 1, 1, 1]), float)
        ok = [self.gate.texture(t) for t in (tex, opacity) if t]
        if tex and all(ok) and all(self.find(t) for t in (tex, opacity) if t):
            m.update(albedo=self.picture(colour, tex, opacity), licence=ok[0]["licence"], source=ok[0]["source"],
                     alpha="blend" if blend else "scissor" if cut else "opaque", cutoff=round(v.get("alphaRef", 127) / 255, 3))
            rgb = to_srgb(factor[:3])
            nm, ao, rough = (t if t and self.gate.texture(t) and self.find(t) else None for t in map(st.get, ("normalMap", "ambientOcclusionMap", "roughnessMap")))
            if nm:
                m["normal"] = self.picture(normal, nm)
            if ao or rough:
                m["orm"] = self.picture(orm, *([rough, ao] if rough else [None, ao]))
                m["roughness"] = float(st.get("roughnessFactor", 1.0 if rough else 0.9))
        else:
            self.withheld.update(t for t, e in zip([t for t in (tex, opacity) if t], ok) if not e)
            if tex and (blend and "water" not in name or SEE_THROUGH.search(name)):
                return None         # a stain, a crack, a fence: nothing without its picture
            base = self.mean(tex) if tex and tex.startswith(OWN) else None
            if tex and base is None:
                base = next(c for k, c in STAND_IN if k in tex.lower())
            rgb = to_srgb(factor[:3] * (to_linear(base) if tex else 1.0))
            m["alpha"] = "blend" if blend else "opaque"
        a = float(factor[3] if len(factor) > 3 else 1.0) * float(st.get("opacityFactor", 1.0) if blend and factor[3:4] == 1 else 1.0)
        m["color"] = [round(float(c), 4) for c in rgb] + [round(a if blend else 1.0, 4)]
        return m
