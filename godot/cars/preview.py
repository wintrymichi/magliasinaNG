"""Run inside Blender: quick pictures of a mesh. PARTS: list of (name, Mesh)."""
import math

import bpy
import numpy as np


COLOURS = {}


def material(name):
    from materials import make
    return make(name)


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for b in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for x in list(b):
            if x.users == 0:
                b.remove(x)


def studio(samples=48, res=(1280, 720), sky=True):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.refresh_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    s.cycles.device = "GPU"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 8
    s.cycles.transparent_max_bounces = 12
    s.render.resolution_x, s.render.resolution_y = res
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    w = s.world or bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    # an overcast-bright sky with a dark horizon band: shows how the surfaces run
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (.10, .10, .10, 1)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (.55, .70, 1.0, 1)
    for pos, c in ((.49, (.14, .14, .13, 1)), (.505, (.10, .12, .10, 1)), (.53, (.16, .19, .17, 1)), (.545, (1.1, 1.1, 1.05, 1)), (.68, (.85, .95, 1.1, 1))):
        e = ramp.color_ramp.elements.new(pos)
        e.color = c
    mp = nt.nodes.new("ShaderNodeMapRange")
    mp.inputs["From Min"].default_value = -1
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mp.inputs["Value"])
    nt.links.new(mp.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = .9
    nt.links.new(bg.outputs[0], out.inputs[0])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.2
    sun.data.angle = .02
    sun.rotation_euler = (math.radians(48), 0, math.radians(150))
    s.collection.objects.link(sun)
    me = bpy.data.meshes.new("ground")
    k = 60
    me.from_pydata([(-k, -k, 0), (k, -k, 0), (k, k, 0), (-k, k, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("ground", me)
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.13, .13, .13, 1)
    b.inputs["Roughness"].default_value = .85
    me.materials.append(m)
    s.collection.objects.link(g)


VIEWS = {
    "front": ((-3.9, 1.35, -5.2), (0, .62, -.1), 34), "rear": ((3.9, 1.6, 5.2), (0, .66, .1), 34),
    "side": ((-9.5, .95, 0), (0, .68, 0), 25), "nose": ((0, .85, -8), (0, .68, 0), 20),
    "tail": ((0, 1.0, 8), (0, .68, 0), 20), "top": ((-2.6, 6.5, -3.2), (0, .5, 0), 34),
    "lamp": ((-1.7, .95, -3.2), (-.55, .62, -1.8), 34), "rearlamp": ((1.7, 1.1, 3.3), (.5, .75, 1.8), 34),
    "wheel": ((-2.6, .55, -1.9), (-.8, .36, -1.3), 32), "door": ((-3.0, 1.2, -.6), (-.7, .85, .1), 40),
    "driver": ((-.36, 1.13, .16), (-.30, 1.02, -1.5), 68), "cabin": ((.55, 1.25, .75), (-.25, .85, -.6), 75),
    "high": ((-3.6, 2.6, -4.4), (0, .55, -.2), 34),
}


def shoot(path, view):
    s = bpy.context.scene
    at, to, fov = VIEWS[view] if isinstance(view, str) else view
    cam = bpy.data.objects.get("cam")
    if not cam:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        s.collection.objects.link(cam)
    from mathutils import Vector
    b = lambda v: Vector((v[0], -v[2], v[1]))
    cam.location = b(at)
    cam.rotation_euler = (b(to) - b(at)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = .03
    s.camera = cam
    s.render.filepath = path
    s.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def sheet(files, out, cols=2):
    """Puts pictures together into one."""
    ims = [bpy.data.images.load(f) for f in files]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    a = np.zeros((rows * h, cols * w, 4), np.float32)
    a[..., 3] = 1
    for i, im in enumerate(ims):
        px = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(px)
        r, c = rows - 1 - i // cols, i % cols
        a[r * h:(r + 1) * h, c * w:(c + 1) * w] = px.reshape(h, w, 4)
        bpy.data.images.remove(im)
    im = bpy.data.images.new("sheet", cols * w, rows * h)
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = out
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
