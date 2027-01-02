"""A quick picture of the model with Cycles, to judge the shape; the game's own paint is in game/shaders/tank.gdshader."""
import math

import bpy
from mathutils import Matrix, Vector

import parts
import tank as T

LOOKS = {"paint": (.115, .125, .065, .62, 0), "steel": (.10, .095, .09, .45, .8), "rubber": (.018, .018, .018, .85, 0), "black": (.015, .015, .016, .5, 0),
         "canvas": (.17, .15, .10, .95, 0), "glass": (.01, .02, .03, .04, .3), "lamp_front": (.9, .9, .85, .1, 0), "lamp_rear": (.5, .01, .01, .2, 0),
         "plate": (.8, .8, .8, .4, 0), "rope": (.12, .11, .10, .6, .6)}


def path():
    """The track's links at rest: (z, y, angle), as game/tank/tank_body.gd does it."""
    def arc(c, r, a, b, n=16):
        return [(c[0] + math.cos(a + (b - a) * i / n) * r, c[1] + math.sin(a + (b - a) * i / n) * r) for i in range(n + 1)]
    low = T.ROAD_Y - T.ROAD_R
    p = arc(T.IDLER, T.IDLER[2], math.pi / 2, math.pi * 1.5 - .55)
    p += [(z, low) for z in T.ROAD_Z]
    p += arc(T.SPROCKET, T.SPROCKET[2], -math.pi / 2 + .55, math.pi / 2)
    top = len(p)
    p += [(T.SPROCKET[0] + (T.IDLER[0] - T.SPROCKET[0]) * i / 12, 1.11 - .03 * math.sin(math.pi * 3 * i / 12) ** 2) for i in range(1, 12)]
    p.append(p[0])
    out, left = [], 0.0
    for a, b in zip(p, p[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        while left < d:
            t = left / d
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, math.atan2(b[1] - a[1], b[0] - a[0])))
            left += T.PITCH
        left -= d
    return out


def copies(made):
    B = parts.TO_BLENDER.to_4x4()
    for s in (-1, 1):
        flip = Matrix.Rotation(math.pi, 4, "Y") if s < 0 else Matrix()

        def put(n, at, rot=Matrix()):
            q = bpy.data.objects.new(n, made[n].data)
            bpy.context.scene.collection.objects.link(q)
            q.matrix_world = B @ Matrix.Translation(at) @ rot @ flip @ B.inverted()
        for z in T.ROAD_Z:
            put("road", (s * T.TRACK_X, T.ROAD_Y, z))
        put("idler", (s * T.TRACK_X, T.IDLER[1], T.IDLER[0]))
        put("sprocket", (s * T.TRACK_X, T.SPROCKET[1], T.SPROCKET[0]))
        for z, y, a in path():
            put("shoe", (s * T.TRACK_X, y, z), Matrix.Rotation(-a, 4, "X"))


def picture(made, file, views=None):
    for n, (r, g, b, rough, metal) in LOOKS.items():
        m = bpy.data.materials[n]
        m.use_nodes = True
        p = m.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value = (r, g, b, 1)
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
    copies(made)
    for n in ("road", "idler", "sprocket", "shoe"):
        made[n].hide_render = True
    s = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=200)
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .68, .9, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .7
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4
    sun.data.angle = .02
    sun.rotation_euler = (.75, .25, .6)
    s.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = 24
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = 1200, 700
    s.view_settings.view_transform = "AgX"
    views = views or {"front": ((-7.5, 3.3, -9.5), (0, 1.1, -1.0)), "back": ((8, 4.6, 8.5), (0, 1.2, .2)), "side": ((-15, 1.7, -1.0), (0, 1.2, -1.0))}
    for v, (a, b) in views.items():
        a, b = parts.TO_BLENDER @ Vector(a), parts.TO_BLENDER @ Vector(b)
        cam.location = a
        cam.rotation_euler = (b - a).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = file.replace(".png", "_%s.png" % v)
        bpy.ops.render.render(write_still=True)
