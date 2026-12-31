"""The jet's materials: names and looks. The game makes its own from the same table (air/jet_materials.gd, written by export.py)."""
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "game", "air", "models")
# name: (r, g, b linear, roughness, metallic, extras)
TABLE = {
    "skin": (1, 1, 1, .5, 0, {"maps": 1}),
    "skin_plain": (.075, .092, .112, .42, .1, {}),
    "accent": (.42, .018, .014, .32, 0, {}),
    "gap": (.012, .013, .014, .85, 0, {"two": 1}),
    "bay": (.42, .44, .42, .6, 0, {"two": 1}),
    "duct": (.30, .31, .32, .5, 0, {"two": 1}),
    "tub": (.05, .053, .056, .7, 0, {"two": 1}),
    "burnt": (.20, .165, .14, .36, .9, {}),
    "soot": (.028, .026, .025, .75, .4, {"two": 1}),
    "canopy": (.10, .085, .045, .03, 0, {"alpha": .30}),
    "hud": (.35, .60, .50, .02, 0, {"alpha": .10, "two": 1}),
    "alu": (.55, .56, .58, .32, 1, {}),
    "chrome": (.75, .76, .78, .10, 1, {}),
    "white": (.62, .63, .62, .42, 0, {}),
    "black": (.012, .012, .013, .55, 0, {}),
    "dash": (.040, .042, .046, .68, 0, {}),
    "cloth": (.030, .033, .034, .95, 0, {}),
    "yellow": (.75, .45, .02, .5, 0, {}),
    "suit": (.085, .098, .062, .92, 0, {}),
    "strap": (.040, .044, .032, .85, 0, {}),
    "helmet": (.66, .67, .68, .22, 0, {}),
    "visor": (.010, .012, .016, .04, .6, {}),
    "tyre": (.014, .014, .014, .85, 0, {}),
    "screen_l": (.004, .006, .008, .15, 0, {"glow": (.02, .10, .06, .8)}),
    "screen_m": (.004, .006, .008, .15, 0, {"glow": (.02, .06, .10, .8)}),
    "screen_r": (.004, .006, .008, .15, 0, {"glow": (.02, .10, .06, .8)}),
    "lamp": (.95, .97, 1.0, .2, 0, {"glow": (1.0, .97, .90, 3.0)}),
    "lamp_red": (.5, .01, .01, .2, 0, {"glow": (1.0, .03, .02, 2.5)}),
    "lamp_green": (.01, .45, .10, .2, 0, {"glow": (.05, 1.0, .25, 2.5)}),
    "lamp_white": (.9, .9, .9, .2, 0, {"glow": (1.0, 1.0, 1.0, 2.5)}),
    "strip": (.42, .50, .30, .4, 0, {"glow": (.45, .75, .25, .25)}),
}


def make(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    r, g, b, rough, metal, x = TABLE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (r, g, b, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if "alpha" in x:
        p.inputs["Alpha"].default_value = x["alpha"]
    if "glow" in x:
        p.inputs["Emission Color"].default_value = (*x["glow"][:3], 1)
        p.inputs["Emission Strength"].default_value = x["glow"][3]
    m.use_backface_culling = "two" not in x
    if "maps" in x and os.path.exists(os.path.join(MODELS, "jet_skin.png")):
        def tex(f, data):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.join(MODELS, f), check_existing=True)
            if data:
                t.image.colorspace_settings.name = "Non-Color"
            return t
        nt.links.new(tex("jet_skin.png", 0).outputs[0], p.inputs["Base Color"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex("jet_orm.png", 1).outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], p.inputs["Roughness"])
        nt.links.new(sep.outputs[2], p.inputs["Metallic"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex("jet_n.png", 1).outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], p.inputs["Normal"])
    return m
