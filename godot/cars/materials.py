"""The materials of the cars: names, and how they look. The game makes its own from the same table (car/car_paint.gd)."""
# name: (r, g, b linear, roughness, metallic, extras)
import os

TABLE = {
    "paint": (.40, .012, .010, .16, 0, {"coat": 1}),
    "paint2": (.012, .012, .013, .18, 0, {"coat": 1}),            # black roof, mirrors
    "gap": (.004, .004, .004, .95, 0, {"two": 1}),
    "black": (.012, .012, .013, .55, 0, {"two": 1}),                      # grained plastic
    "gloss": (.006, .006, .007, .08, 0, {"two": 1}),                      # piano black
    "rubber": (.010, .010, .010, .75, 0, {}),
    "under": (.010, .010, .010, .95, 0, {}),
    "glass": (.020, .026, .026, .02, 0, {"alpha": .38}),
    "glass_dark": (.006, .007, .008, .02, 0, {"alpha": .82}),
    "lens": (.06, .065, .07, .02, 0, {"alpha": .10}),
    "chrome": (.75, .76, .78, .08, 1, {}),
    "alu": (.55, .56, .58, .32, 1, {}),
    "rim": (.45, .46, .48, .28, .9, {}),
    "rim_dark": (.030, .031, .034, .30, .6, {}),
    "tyre": (.012, .012, .012, .82, 0, {}),
    "disc": (.38, .38, .39, .34, 1, {}),
    "caliper": (.45, .02, .015, .35, 0, {}),
    "bowl": (.012, .012, .014, .22, .25, {}),                        # inside of the lamps
    "lamp_front": (.95, .97, 1.0, .25, 0, {"glow": (1.0, .98, .95, 1.4)}),
    "bone": (.030, .031, .033, .65, .3, {}),                      # beams and engine behind the panels
    "bowl_red": (.10, .002, .002, .22, .6, {}),
    "reflector": (.36, .006, .006, .12, 0, {}),
    "beam": (.85, .88, .92, .05, .1, {"glow": (1.0, .97, .9, .25)}),
    "dish": (.75, .76, .78, .10, 1, {"glow": (1.0, .93, .78, .0)}),   # spot lamps: a mirror by day, bright at night
    "lamp_rear": (.50, .008, .006, .12, 0, {"glow": (1, .012, .008, .6)}),
    "tail_lens": (.10, .001, .001, .03, 0, {"alpha": .34}),
    "amber": (.75, .22, .01, .15, 0, {}),
    "clear": (.6, .6, .62, .15, .2, {}),
    "plate": (.86, .86, .85, .45, 0, {}),
    "dash": (.036, .036, .038, .68, 0, {}),
    "cloth": (.070, .072, .078, .95, 0, {}),
    "cloth2": (.034, .035, .038, .95, 0, {}),
    "leather": (.026, .026, .027, .48, 0, {}),
    "liner": (.36, .355, .34, .95, 0, {}),
    "carpet": (.024, .024, .025, 1.0, 0, {}),
    "screen": (.006, .008, .012, .12, 0, {"glow": (.02, .035, .06, .5)}),
    "ui_land": (.02, .05, .05, .2, 0, {"glow": (.035, .085, .10, 1.0)}),
    "ui_grey": (.2, .22, .25, .2, 0, {"glow": (.30, .36, .42, .9)}),
    "ui_way": (.05, .3, .8, .2, 0, {"glow": (.05, .45, 1.0, 1.6)}),
    "gauge": (.8, .8, .8, .4, 0, {"glow": (.9, .92, 1.0, .5)}),
    "needle": (.8, .05, .02, .4, 0, {"glow": (1, .1, .03, .8)}),
    "mirror": (.85, .86, .88, .02, 1, {}),
    "accent": (.45, .012, .010, .6, 0, {}),
    "cage": (.55, .56, .55, .4, 0, {}),
    # the open buggy
    "frame": (.011, .011, .012, .30, .25, {}),                    # powder coated tubes
    "arm": (.020, .021, .023, .38, .5, {}),
    "cast": (.20, .205, .21, .50, .8, {}),                        # housings
    "skid": (.34, .35, .36, .42, 1, {"two": 1}),
    "spring": (.80, .15, .008, .28, 0, {}),
    "accent2": (.78, .15, .008, .42, 0, {}),
    "letter": (.72, .72, .69, .55, 0, {}),
    "exhaust": (.40, .38, .36, .25, 1, {}),
}


PLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "car", "models", "number_plate.png")
MAPS = {}                  # material: normal map


def make(name):
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        return m
    r, g, b, rough, metal, x = TABLE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (r, g, b, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if "coat" in x:
        p.inputs["Coat Weight"].default_value = x["coat"]
        p.inputs["Coat Roughness"].default_value = .03
        p.inputs["Roughness"].default_value = .38
    if "alpha" in x:
        p.inputs["Alpha"].default_value = x["alpha"]
    if "glow" in x:
        p.inputs["Emission Color"].default_value = (*x["glow"][:3], 1)
        p.inputs["Emission Strength"].default_value = x["glow"][3]
    if name == "plate":
        tx = m.node_tree.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(PLATE, check_existing=True)
        m.node_tree.links.new(tx.outputs[0], p.inputs["Base Color"])
    m.use_backface_culling = "two" not in x
    if name in MAPS:
        nt = m.node_tree
        im = bpy.data.images.load(MAPS[name], check_existing=False)
        im.colorspace_settings.name = "Non-Color"
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = im
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = .35
        nt.links.new(tx.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], p.inputs["Normal"])
        nt.links.new(nm.outputs[0], p.inputs["Coat Normal"])
    return m
