"""Pictures of the jet with Cycles on the processor:  python3 preview.py <file.blend> <out folder> [view ...]"""
import math
import os
import sys

import bpy
from mathutils import Vector

VIEWS = {
    "front": ((-8.5, 2.6, -13.5), (0, 1.9, -.6), 40), "rear": ((9.5, 3.6, 12.5), (0, 1.8, .4), 38), "side": ((-24, 2.2, -.3), (0, 2.0, -.3), 36),
    "top": ((-.01, 22, -.4), (0, 1, -.4), 42), "low": ((-6.5, .5, -10), (0, 1.9, -1), 45), "cockpit": ((-2.6, 3.7, -5.2), (0, 2.4, -2.9), 42),
    "nozzle": ((2.6, 2.6, 9.6), (0, 2.0, 5.5), 40), "gear": ((-4.2, .8, -3.6), (-.6, .9, .6), 45), "eye": ((0, 2.72, -2.62), (0, 2.42, -5.2), 80),
    "hero": ((-7.6, 1.5, -12.2), (.2, 1.75, -.4), 41), "tail": ((8.6, 3.3, 11.4), (-.2, 1.7, .3), 42),
    "belly": ((-5, -5.5, -7), (0, 1.8, -.4), 60), "quarter": ((-9.5, 4.6, -10.5), (0, 1.8, -.2), 40)}


def world(sun=(48, 150)):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 16
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out, bg = nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeBackground")
    tc, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (.12, .12, .12, 1)
    ramp.color_ramp.elements[1].color = (.22, .40, .85, 1)
    for pos, c in ((.49, (.16, .17, .15, 1)), (.505, (.30, .36, .42, 1)), (.53, (.80, .88, .95, 1)), (.62, (.50, .68, .98, 1))):
        ramp.color_ramp.elements.new(pos).color = c
    mp = nt.nodes.new("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value = -1
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mp.inputs["Value"])
    nt.links.new(mp.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    o = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    o.data.energy, o.data.angle = 4.0, .01
    o.rotation_euler = (math.radians(sun[0]), 0, math.radians(sun[1]))
    s.collection.objects.link(o)
    me = bpy.data.meshes.new("ground")
    k = 400
    me.from_pydata([(-k, -k, 0), (k, -k, 0), (k, k, 0), (-k, k, 0)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.17, .17, .165, 1)
    b.inputs["Roughness"].default_value = .8
    me.materials.append(m)
    s.collection.objects.link(bpy.data.objects.new("ground", me))


def shoot(path, view, res=(1280, 720)):
    s = bpy.context.scene
    at, to, fov = VIEWS[view] if isinstance(view, str) else view
    cam = bpy.data.objects.get("cam")
    if not cam:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        s.collection.objects.link(cam)
    b = lambda v: Vector((v[0], -v[2], v[1]))
    cam.location = b(at)
    cam.rotation_euler = (b(to) - b(at)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = .03
    s.camera = cam
    bpy.data.objects["ground"].hide_render = view == "belly"
    s.render.resolution_x, s.render.resolution_y = res
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(sys.argv[1]))
    world()
    big = os.environ.get("BIG")
    if big:
        bpy.context.scene.cycles.samples = 32
    for v in sys.argv[3:] or ["front", "rear"]:
        shoot(os.path.join(sys.argv[2], v + ".png"), v, (1920, 1080) if big else (1000, 562))
