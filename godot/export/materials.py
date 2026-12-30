"""BeamNG's materials as the package's materials.json, with the licence gate.

Nothing of the game goes out. shared/asset_map.json (made by hand, godot/CREDITS.md) says what may:
  materials {BeamNG name or pattern: package material}   replaces the material whole
  textures  {level path or pattern: {licence, source}}   one of the pipeline's own textures that may be used again
  shapes    {forest type or shape path: {mesh, ...}}     a free mesh for a shape of the game
Whatever it does not name is not cleared: the material keeps a flat colour, never a file."""
import fnmatch
import hashlib
import json
import os
import re

import numpy as np
from PIL import Image

OWN = "/levels/ticino/"
PIPELINE = {"licence": "CC BY-NC 4.0", "source": "MagliasinaNG pipeline: a flat colour, no file"}
# colours (sRGB) standing in for the game's textures; the material's own factor multiplies them
STAND_IN = (("asphalt", (0.40, 0.40, 0.40)), ("cobble", (0.52, 0.50, 0.47)), ("curb", (0.64, 0.63, 0.60)),
            ("concrete", (0.62, 0.61, 0.58)), ("grass", (0.36, 0.42, 0.22)), ("", (0.55, 0.55, 0.53)))
SEE_THROUGH = re.compile(r"chainlink")          # without its cut-out texture it would be a solid wall


def to_srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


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
    def __init__(self, defs, find, gate, out):
        self.defs, self.find, self.gate, self.out = defs, find, gate, out
        self.done, self.colour, self.withheld, self.missing = {}, {}, set(), set()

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

    def write_texture(self, colour, opacity):
        """An own texture as PNG, the separate opacity map in its alpha. Named by its content: the same picture once."""
        im = Image.open(self.find(colour)).convert("RGBA")
        if opacity:
            im.putalpha(Image.open(self.find(opacity)).convert("L").resize(im.size))
        elif im.getextrema()[3][0] == 255:
            im = im.convert("RGB")
        name = "textures/%s_%s.png" % (re.sub(r"\W+", "_", os.path.basename(colour).split(".")[0]),
                                       hashlib.sha256(im.mode.encode() + im.tobytes()).hexdigest()[:8])
        p = os.path.join(self.out, name)
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            im.save(p)
        return name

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
             "vertex_color": bool(st.get("vertColor")), "uv_scale": [1, 1], "world_m": None, "decal_order": 0,
             "ground": v.get("groundType", "default").upper() if v.get("groundType") else "default", **PIPELINE}
        given = self.gate.get("materials", name)
        if given:
            return {**m, **given}
        tex, opacity = st.get("baseColorMap"), st.get("opacityMap")
        blend, cut = bool(v.get("translucent")), bool(v.get("alphaTest"))
        factor = np.asarray(st.get("baseColorFactor", [1, 1, 1, 1]), float)
        ok = [self.gate.texture(t) for t in (tex, opacity) if t]
        if tex and all(ok) and all(self.find(t) for t in (tex, opacity) if t):
            m.update(albedo=self.write_texture(tex, opacity), licence=ok[0]["licence"], source=ok[0]["source"],
                     alpha="blend" if blend else "scissor" if cut else "opaque", cutoff=round(v.get("alphaRef", 127) / 255, 3))
            rgb = to_srgb(factor[:3])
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
        m["decal_order"] = int(blend and "water" not in name) + 2 * int("paint" in name)
        return m
