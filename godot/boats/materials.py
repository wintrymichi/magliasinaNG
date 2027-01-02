"""The boats' materials: names and looks. The game makes its own from the same table (boat/boat_materials.gd, written by export.py)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "game", "boat", "models")
# name: (r, g, b linear, roughness, metallic, extras); map: picture, with the metres that it shows across and along
TABLE = {
    "paint": (.60, .61, .60, .14, 0, {"coat": 1}),                 # the colour that the player chooses
    "hull_wood": (1, 1, 1, .30, 0, {"coat": 1, "map": ("wood_hull", 1.2, 4.8)}),
    "deck_wood": (1, 1, 1, .28, 0, {"coat": 1, "map": ("wood_deck", 1.2, 4.8)}),
    "trim_wood": (.115, .030, .012, .22, 0, {"coat": 1}),
    "teak": (1, 1, 1, .72, 0, {"map": ("wood_teak", 1.2, 4.8)}),
    "gel": (.72, .72, .70, .16, 0, {"coat": 1}),
    "gel_grey": (.34, .35, .36, .55, 0, {}),                        # the rough surface to walk on
    "stripe": (.74, .73, .69, .25, 0, {}),
    "under": (.13, .018, .014, .62, 0, {}),                          # paint under the water line
    "under_dark": (.018, .024, .034, .55, 0, {}),
    "gap": (.006, .006, .006, .95, 0, {"two": 1}),
    "black": (.014, .014, .015, .50, 0, {"two": 1}),
    "gloss": (.007, .007, .008, .08, 0, {"two": 1, "coat": 1}),
    "rubber": (.012, .012, .012, .80, 0, {}),
    "chrome": (.76, .77, .79, .07, 1, {}),
    "steel": (.55, .56, .58, .24, 1, {}),
    "bronze": (.46, .27, .12, .30, 1, {}),
    "glass": (.10, .13, .13, .02, 0, {"alpha": .22, "two": 1}),
    "glass_dark": (.010, .012, .014, .02, 0, {"alpha": .72, "two": 1}),
    "seat": (.60, .55, .44, .55, 0, {}),
    "seat_red": (.28, .020, .016, .50, 0, {}),
    "seat_dark": (.035, .037, .042, .60, 0, {}),
    "inside": (.50, .47, .40, .70, 0, {"two": 1}),
    "inside_dark": (.060, .062, .066, .75, 0, {"two": 1}),
    "gauge": (.82, .80, .72, .35, 0, {"glow": (1.0, .92, .75, .0)}),
    "needle": (.03, .03, .03, .4, 0, {}),
    "screen": (.006, .010, .014, .10, 0, {"glow": (.03, .12, .20, .7)}),
    "lamp_red": (.5, .01, .01, .2, 0, {"glow": (1.0, .03, .02, .0)}),
    "lamp_green": (.01, .45, .10, .2, 0, {"glow": (.05, 1.0, .25, .0)}),
    "lamp_white": (.9, .9, .88, .2, 0, {"glow": (1.0, .95, .85, .0)}),
    "flag": (1, 1, 1, .8, 0, {"two": 1, "flag": 1}),
    "letters": (.72, .72, .70, .4, 0, {}),
    "letters_dark": (.02, .025, .04, .4, 0, {}),
    "gold": (.70, .45, .14, .25, .9, {}),
    "rope": (.55, .50, .40, .95, 0, {}),
    "fender": (.03, .055, .16, .6, 0, {}),
    "green": (.020, .115, .060, .30, 0, {"coat": 1}),
    "oar": (.50, .30, .13, .45, 0, {}),
    "bucket": (.55, .09, .02, .5, 0, {"two": 1}),
}


def make(name):
    import bpy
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
    if "coat" in x:
        p.inputs["Coat Weight"].default_value = 1.0
        p.inputs["Coat Roughness"].default_value = .03
    if "alpha" in x:
        p.inputs["Alpha"].default_value = x["alpha"]
    if "map" in x:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(MODELS, x["map"][0] + ".png"), check_existing=True)
        nt.links.new(t.outputs[0], p.inputs["Base Color"])
    if name == "flag":
        p.inputs["Base Color"].default_value = (.62, .01, .01, 1)
    m.use_backface_culling = "two" not in x
    return m
