"""The show windows of Ticino as small modelled rooms, rendered with Cycles (Blender as a module).

    python shop_scenes.py OUT [--only name,name] [--samples 96] [--preview]

Every scene gives two pictures of W x H m at the glass, seen from EYE m before its middle: the room with what stands at its back wall, and
with an alpha what stands in the window itself, as if it stood in a plane DEPTH m behind the glass. The game's shader looks through the
glass into the room and puts the two planes and the walls where the eye would see them (shaders/shopwin.gdshaderinc).
"""
import math
import os
import sys

import bpy
import addon_utils                                                            # comes with bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shop_things as st                                                     # noqa: E402

W, H, EYE, EYE_Z = 3.0, 3.25, 4.0, 1.5
PX = 256                                 # pixels per metre: 768 x 832
SCENES = {}


def scene(depth=0.55, back=2.0):
    def put(fn):
        SCENES[fn.__name__] = (fn, depth, back)
        return fn
    return put


class Shop:
    """The empty room. `front`: what stands in the window; the rest belongs to the room."""

    def __init__(self, back):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        addon_utils.enable("io_scene_gltf2")
        st.reset()
        self.back, self.front, self.n = back, set(), 0

    def window(self):
        """Everything made since the last call stands in the window."""
        new = [o for o in bpy.context.scene.objects if "seen" not in o]
        for o in new:
            o["seen"] = 1
            self.front.add(o.name)

    def room(self):
        for o in bpy.context.scene.objects:
            o["seen"] = 1

    def walls(self, wall, floor, ceiling=(238, 236, 230), side=None, base=0.12):
        """Materials or colours. The floor of the window lies `base` m over the pavement."""
        m = lambda c, k: c if not isinstance(c, tuple) else st.mat(k, c)
        b, a, t = self.back, W / 2, 0.05
        st.box(-a - t, a + t, b, b + t, 0, H, m(wall, "plaster"), 0)
        for s in (-1, 1):
            st.box(min(s * a, s * (a + t)), max(s * a, s * (a + t)), 0, b, 0, H, m(side or wall, "plaster"), 0)
        st.box(-a, a, 0, b, base - 0.1, base, m(floor, "wood"), 0)
        st.box(-a, a, 0, b, H - 0.05, H, m(ceiling, "plaster"), 0)
        self.floor = base
        self.room()

    def spot(self, x, y, tx, ty, tz, watt=55, warm=(1.0, 0.80, 0.58), size=0.05, angle=48, lamp=True):
        """A spot on the ceiling with its can."""
        z = H - 0.16
        L = bpy.data.lights.new("spot", "SPOT")
        L.energy, L.color, L.shadow_soft_size, L.spot_size, L.spot_blend = watt, warm, size, math.radians(angle), 0.6
        o = bpy.data.objects.new("spot", L)
        d = st.Vector((tx - x, ty - y, tz - z))
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        o.location = (x, y, z)
        bpy.context.scene.collection.objects.link(o)
        if lamp:
            st.lathe([(0.001, 0.06), (0.035, 0.06), (0.038, -0.05), (0.034, -0.05), (0.03, -0.02)], st.mat("plain", (40, 40, 42)), (x, y, z), 20, o.rotation_euler)
            st.lathe([(0.001, -0.018), (0.03, -0.02)], st.mat("glow", (255, 226, 180), scale=14.0), (x, y, z), 20, o.rotation_euler)

    def panel(self, x, y, z, sx, sy, watt, colour=(1.0, 0.9, 0.78), rot=(0, 0, 0)):
        L = bpy.data.lights.new("area", "AREA")
        L.shape, L.size, L.size_y, L.energy, L.color = "RECTANGLE", sx, sy, watt * (0.45 if z > 2.5 else 1.0), colour
        o = bpy.data.objects.new("area", L)
        o.location, o.rotation_euler = (x, y, z), rot
        o.visible_camera = False
        bpy.context.scene.collection.objects.link(o)


def render(name, out, samples, scale):
    fn, depth, back = SCENES[name]
    s = Shop(back)
    fn(s, np.random.default_rng(sum(map(ord, name)) * 7919))
    sc = bpy.context.scene
    for o in sc.objects:                                     # what nobody assigned stands in the room
        o["seen"] = 1
    # daylight comes in through the glass, little against the lamps
    s.panel(0, -0.9, 1.9, 3.4, 2.6, 60, (0.78, 0.88, 1.0), (math.radians(90), 0, 0))
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.62, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.12
    cam = bpy.data.cameras.new("cam")
    c = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(c)
    c.location, c.rotation_euler = (0, -EYE, EYE_Z), (math.radians(90), 0, 0)
    sc.camera = c
    sc.render.resolution_x, sc.render.resolution_y = int(W * PX * scale), int(H * PX * scale)
    big = max(W, H)
    cam.sensor_fit = "AUTO"
    cam.sensor_width = 36
    cam.lens = 36 * EYE / big
    cam.shift_y = (H / 2 - EYE_Z) / big
    cam.clip_start = 0.1
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples, cy.use_denoising, cy.max_bounces, cy.caustics_reflective, cy.caustics_refractive = samples, True, 8, False, False
    cy.use_adaptive_sampling, cy.adaptive_threshold, cy.sample_clamp_indirect = True, 0.02, 4.0
    cy.transparent_max_bounces = 12
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "AgX" if False else "Standard"
    sc.view_settings.exposure = getattr(s, "exposure", 0.0)
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.color_depth = "16"
    solid = [o for o in sc.objects if o.type == "MESH"]
    got = {}
    for part in ("room", "front"):
        for o in solid:
            o.visible_camera = (o.name in s.front) == (part == "front")
        f = sc.render.filepath = os.path.join(out, f"{name}_{part}.exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(f)
        a = np.empty(len(im.pixels), np.float32)
        im.pixels.foreach_get(a)
        got[part] = a.reshape(im.size[1], im.size[0], 4)[::-1]
        bpy.data.images.remove(im)
        os.remove(f)
    develop(got, name, out)


def develop(got, name, out):
    """Exposure by the scene's own light, as an eye or a camera would, a soft shoulder; PNG with straight alpha."""
    from PIL import Image
    room, front = got["room"][..., :3], got["front"]
    a = np.clip(front[..., 3:], 0, 1)
    both = room * (1 - a) + front[..., :3]                                  # what comes out of Cycles is premultiplied
    k = slice(int(both.shape[0] * 0.2), int(both.shape[0] * 0.95))
    lum = both[k] @ np.array([0.2126, 0.7152, 0.0722])
    geo = math.exp(float(np.log(np.maximum(lum, 1e-3)).mean()))
    e = (0.15 / geo) ** 0.62

    def curve(x):
        x = np.maximum(x * e, 0)
        L = (x @ np.array([0.2126, 0.7152, 0.0722]))[..., None] + 1e-6
        by_l, by_c = x / L * (1 - np.exp(-1.35 * L ** 1.12)), 1 - np.exp(-1.35 * x ** 1.12)
        y = np.clip(0.45 * by_l + 0.55 * by_c, 0, 1)
        return np.where(y <= 0.0031308, y * 12.92, 1.055 * y ** (1 / 2.4) - 0.055)
    R = curve(room)
    F = curve(front[..., :3] / np.maximum(a, 1e-4)) * (a > 1e-4)
    Image.fromarray((R * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, name + "_room.png"))
    Image.fromarray((np.concatenate([F, a], 2) * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(out, name + "_front.png"))
    print(name, "light", round(geo, 3), "exposure", round(e, 2))


# ---------------------------------------------------------------- the shops
WHITE, OAK, WALNUT, BLACK, BRASS = (240, 238, 233), (176, 132, 88), (104, 68, 44), (34, 34, 36), (196, 158, 92)


def plinth(x, y, w, d, h, c=WHITE, z=0.12, kind="plain"):
    return st.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + h, st.mat(kind, c), 0.006)


def shelf(x0, x1, y0, y1, z, c=OAK, t=0.028, kind="wood"):
    return st.box(x0, x1, y0, y1, z - t, z, st.mat(kind, c), 0.003)


def dressed(s, x, y, pose, turn, clothes, man=False, skin=(238, 234, 228), seed=0, z=0.12, head=True, long=None, tie=None):
    """A dummy with [(kind, material)], from the skin outwards."""
    d = st.dummy(st.mat("gloss", skin), man, pose, head)
    parts = [d]
    for i, (kind, m) in enumerate(clothes):
        g = st.garment(kind, m, man, pose, d, seed=seed + i, long=1.0 if man and kind == "shirt" else long)
        parts.append(g)
    for o in parts:
        o.location, o.rotation_euler = (x, y, z + 0.02), (0, 0, turn)
    st.lathe([(0.001, 0.0), (0.19, 0.0), (0.19, 0.012), (0.001, 0.014)], st.mat("metal", (200, 200, 198)), (x, y, z))
    if tie:
        t = st.tube([(0, -0.064, 1.475), (0, -0.108, 1.44), (0, -0.140, 1.36), (0, -0.150, 1.25), (0, -0.146, 1.12)], [0.016, 0.020, 0.026, 0.032, 0.030], st.mat("cloth", tie), 12)
        t.scale = (1.0, 1.0, 1.0)
        b = st.join([t] + [st.lathe([(0.001, 0.004), (0.010, 0.002), (0.010, 0)], st.mat("gloss", (30, 26, 24)), (0.016, -0.153, q), 14, (math.pi / 2, 0, 0)) for q in (1.13, 1.03)])
        b.location, b.rotation_euler = (x, y, z + 0.02), (0, 0, turn)
    return parts


def frame_on_wall(s, im, x, z, w, h, y=None, rim=BLACK):
    y = (s.back if y is None else y) - 0.03
    st.box(x - w / 2 - 0.02, x + w / 2 + 0.02, y, y + 0.03, z - h / 2 - 0.02, z + h / 2 + 0.02, st.mat("plain", rim), 0.003)
    st.plane(x - w / 2, x + w / 2, z - h / 2, z + h / 2, y - 0.002, st.picture(im, 0.4))


def scenery(rng, w=300, h=220, kind=None):
    """A picture of hills, a lake, a town or a house, painted in soft bands: posters and adverts."""
    from PIL import Image, ImageDraw, ImageFilter
    y = np.linspace(0, 1, h)[:, None, None]
    sky = [((96, 150, 206), (236, 226, 206)), ((236, 150, 100), (250, 222, 170)), ((120, 176, 220), (232, 240, 244))][int(rng.integers(3))]
    a = np.array(sky[0]) * (1 - y) + np.array(sky[1]) * y
    im = Image.fromarray(np.broadcast_to(a, (h, w, 3)).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for k in range(4):
        base, c = h * (0.42 + 0.11 * k), np.array([(122, 146, 170), (92, 122, 132), (70, 104, 82), (54, 84, 50)][k])
        x = np.arange(w + 1)
        q = base - h * 0.16 * (1 - 0.2 * k) * (np.sin(x / w * rng.uniform(3, 8) + rng.uniform(0, 6)) * 0.6 + 0.25 * np.sin(x / w * rng.uniform(14, 30) + rng.uniform(0, 6)) + 0.1 * np.sin(x / w * 70))
        d.polygon([(0, h)] + list(zip(x.tolist(), q.tolist())) + [(w, h)], fill=tuple(int(v) for v in c))
    if kind != "hills":
        d.rectangle([0, h * 0.80, w, h], fill=(70, 120, 150))
        for i in range(26):
            u, v = rng.uniform(0, w), rng.uniform(h * 0.81, h)
            d.line([u, v, u + w * 0.08, v], fill=(150, 186, 200))
    if kind == "house":
        u, v, e = w * rng.uniform(0.2, 0.45), h * 0.5, w * 0.36
        d.rectangle([u, v, u + e, h * 0.86], fill=(238, 226, 204))
        d.polygon([(u - e * 0.07, v), (u + e / 2, v - h * 0.16), (u + e * 1.07, v)], fill=(158, 82, 58))
        for i in range(3):
            for j in range(2):
                d.rectangle([u + e * (0.12 + 0.3 * i), v + h * (0.05 + 0.15 * j), u + e * (0.26 + 0.3 * i), v + h * (0.13 + 0.15 * j)], fill=(70, 86, 98))
    return im.filter(ImageFilter.GaussianBlur(0.8))


def advert(rng, w=210, h=297, kind="house"):
    """A sheet of an agency: a photo, a band and lines of text that say nothing."""
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), (250, 249, 246))
    d = ImageDraw.Draw(im)
    im.paste(scenery(rng, w - 16, int(h * 0.56), kind), (8, 8))
    c = ((28, 74, 110), (176, 52, 44), (44, 100, 74))[int(rng.integers(3))]
    d.rectangle([8, int(h * 0.60), w - 8, int(h * 0.67)], fill=c)
    for i in range(6):
        d.rectangle([14, int(h * (0.71 + 0.032 * i)), 14 + int((w - 34) * rng.uniform(0.5, 1)), int(h * (0.71 + 0.032 * i)) + 3], fill=(120, 120, 120))
    d.rectangle([14, int(h * 0.92), int(w * 0.5), int(h * 0.965)], fill=c)
    return im


def pendant(s, x, y, z, r=0.16, c=BRASS, watt=18, kind="dome", warm=(1.0, 0.72, 0.42)):
    """A hanging lamp, its rim at z."""
    m = st.mat("gold" if c == BRASS else "gloss", c)
    st.tube([(x, y, H - 0.05), (x, y, z + r)], 0.003, st.mat("plain", BLACK), 6)
    P = {"dome": [(0.02, r * 0.95), (r * 0.45, r * 0.85), (r * 0.82, r * 0.5), (r, 0), (r * 0.98, 0), (r * 0.8, r * 0.47), (r * 0.44, r * 0.81), (0.001, r * 0.88)],
         "cone": [(0.02, r * 1.2), (0.05, r * 1.18), (r, 0), (r * 0.98, 0), (0.045, r * 1.12), (0.001, r * 1.14)],
         "globe": [(0.001, r * 2), (r * 0.5, r * 1.87), (r * 0.87, r * 1.5), (r, r), (r * 0.87, r * 0.5), (r * 0.5, r * 0.13), (0.001, 0)]}[kind]
    if kind == "globe":
        st.lathe(P, st.mat("glow", (255, 222, 176), scale=5.0), (x, y, z))
    else:
        st.lathe(P, m, (x, y, z))
        st.lathe([(0.001, 0.08), (0.03, 0.05), (0.035, 0.02), (0.02, -0.01), (0.001, -0.018)], st.mat("glow", (255, 214, 160), scale=22.0), (x, y, z + 0.03), 20)
    L = bpy.data.lights.new("bulb", "POINT")
    L.energy, L.color, L.shadow_soft_size = watt, warm, 0.06
    o = bpy.data.objects.new("bulb", L)
    o.location = (x, y, z - 0.03)
    bpy.context.scene.collection.objects.link(o)


@scene(0.55, 2.0)
def abiti_donna(s, rng):
    s.walls((214, 204, 190), (150, 118, 88))
    st.box(-0.75, 0.75, 1.9, 2.0, 0.12, 2.75, st.mat("cloth", (132, 52, 44)), 0.01)
    s.room()
    dressed(s, -0.50, 0.55, "hip", 0.25, [("dress", st.mat("cloth", (22, 78, 86)))], seed=3)
    dressed(s, 0.44, 0.66, "walk", -0.3, [("dress", st.mat("cloth", (226, 208, 176)))], seed=8, long=0.42)
    plinth(0.0, 0.34, 0.30, 0.26, 0.34)
    st.turned(st.bag("flap", st.mat("leather", (150, 72, 38)), w=0.24, h=0.17), (0.0, 0.34, 0.462), 0.1)
    s.window()
    for x in (-0.9, -0.3, 0.3, 0.9):
        s.spot(x, 0.15, x * 0.62, 0.62, 1.05, 110)
    s.spot(0, 1.1, 0, 2.0, 1.7, 90)


@scene(0.6, 2.1)
def abiti_uomo(s, rng):
    s.walls((74, 82, 90), (92, 66, 48), side=(66, 74, 82))
    st.tube([(-0.95, 1.85, 1.72), (0.95, 1.85, 1.72)], 0.012, st.mat("gold"))
    for i in range(20):
        c = ((40, 48, 66), (96, 98, 104), (30, 32, 36), (122, 92, 64), (190, 184, 172), (64, 76, 62))[int(rng.integers(6))]
        st.turned(st.hung(st.mat("cloth", c), rng.uniform(0.62, 0.78), i), (-0.86 + 0.09 * i, 1.85, 1.72), rng.uniform(-0.12, 0.12))
    shelf(-1.0, 1.0, 1.62, 2.1, 2.02, WALNUT)
    for i in range(5):
        st.turned(st.folded([((52, 70, 96), (186, 176, 160), (110, 40, 42), (70, 84, 66), (214, 206, 190))[int(rng.integers(5))] for _ in range(4)], rng), (-0.78 + 0.39 * i, 1.84, 2.02))
    s.room()
    dressed(s, -0.44, 0.62, "stand", 0.18, [("trousers", st.mat("cloth", (70, 72, 78))), ("shirt", st.mat("cloth", (236, 236, 232))), ("jacket", st.mat("cloth", (38, 46, 66)))], True, (226, 222, 216), 4, tie=(120, 30, 38))
    dressed(s, 0.50, 0.60, "stand", -0.22, [("trousers", st.mat("cloth", (40, 42, 50))), ("shirt", st.mat("knit", (224, 216, 200))), ("coat", st.mat("cloth", (146, 112, 78)))], True, (226, 222, 216), 9)
    plinth(0.02, 0.34, 0.34, 0.3, 0.22, (48, 50, 54))
    for q in (-0.055, 0.055):
        st.turned(st.shoe("loafer", st.mat("leather", (92, 48, 26))), (0.02 + q, 0.33, 0.341), q * 2 + 0.1)
    s.window()
    for x in (-0.85, -0.3, 0.3, 0.85):
        s.spot(x, 0.15, x * 0.6, 0.62, 1.1, 130)
    for x in (-0.6, 0.6):
        s.spot(x, 1.1, x, 1.95, 1.6, 110)


@scene(0.6, 2.2)
def boutique(s, rng):
    s.walls((232, 224, 214), (196, 184, 168), side=(226, 218, 206))
    st.tube([(-1.05, 2.0, 1.62), (0.15, 2.0, 1.62)], 0.010, st.mat("gold"))
    pal = ((214, 120, 96), (236, 208, 150), (244, 240, 232), (110, 140, 128), (196, 90, 84), (230, 190, 180), (96, 116, 148))
    for i in range(13):
        st.turned(st.hung(st.mat("cloth", pal[int(rng.integers(7))]), rng.uniform(0.6, 1.0), i), (-1.0 + 0.088 * i, 2.0, 1.62), rng.uniform(-0.15, 0.15))
    st.model("ornate_mirror_01", (0.78, 2.14, 0.72), tall=1.35)
    s.room()
    dressed(s, 0.50, 0.66, "arm", -0.25, [("trousers", st.mat("cloth", (236, 230, 218))), ("shirt", st.mat("knit", (198, 92, 74)))], seed=5)
    st.model("round_wooden_table_01", (-0.42, 0.72, 0.12), tall=0.62)
    st.turned(st.folded([(236, 226, 206), (206, 128, 104), (122, 148, 138), (240, 236, 228)], rng), (-0.60, 0.66, 0.74), 0.1)
    st.turned(st.folded([(92, 112, 142), (226, 196, 148), (196, 92, 82)], rng), (-0.24, 0.68, 0.74), -0.12)
    st.turned(st.bag("tote", st.mat("leather", (226, 200, 160)), w=0.32, h=0.25), (-0.44, 0.40, 0.12), 0.15)
    st.model("ceramic_vase_01", (-0.42, 0.90, 0.74), tall=0.36)
    s.window()
    for x in (-0.8, -0.3, 0.35, 0.8):
        s.spot(x, 0.18, x * 0.7, 0.66, 0.95, 105, (1, 0.84, 0.66))
    for x in (-0.7, 0.5):
        s.spot(x, 1.2, x, 2.1, 1.3, 90, (1, 0.84, 0.66))


def _shoe_row(z, y, kinds, rng, n, x0=-0.9, x1=0.9, pair=True):
    pal = {"loafer": ((92, 48, 26), (30, 28, 30), (128, 74, 40), (72, 30, 34)), "pump": ((164, 34, 40), (26, 24, 28), (214, 182, 150), (40, 54, 96)),
           "sneaker": ((236, 234, 228), (52, 74, 110), (190, 60, 50), (120, 130, 120)), "boot": ((84, 46, 26), (28, 26, 28), (142, 98, 60))}
    for i in range(n):
        k = kinds[i % len(kinds)]
        c = pal[k][int(rng.integers(len(pal[k])))]
        sh = st.shoe(k, st.mat("leather" if k != "sneaker" else "cloth", c), st.mat("plain", (244, 242, 236)) if k == "sneaker" else None)
        x, a = x0 + (x1 - x0) * (i + 0.5) / n, rng.uniform(0.9, 1.15) * (1 if i % 2 else -1)
        st.turned(sh, (x - 0.045, y, z + 0.002), a)
        if pair:
            st.again(sh, (x + 0.055, y + 0.075, z + 0.002), (0, 0, a * 0.85))


@scene(0.5, 1.5)
def scarpe(s, rng):
    s.walls((222, 212, 198), (138, 104, 74))
    for j, z in enumerate((0.95, 1.32, 1.69, 2.06)):
        shelf(-1.05, 1.05, 1.20, 1.5, z, WALNUT)
        st.box(-1.05, 1.05, 1.215, 1.225, z - 0.036, z - 0.029, st.mat("glow", (255, 220, 170), scale=7.0), 0)
        _shoe_row(z, 1.34, (("loafer", "boot"), ("pump", "loafer"), ("sneaker",), ("boot", "pump"))[j], rng, 6)
    s.room()
    for x, h, y, ks in ((-0.62, 0.42, 0.52, ("boot",)), (0.0, 0.24, 0.42, ("pump",)), (0.60, 0.50, 0.55, ("loafer",))):
        plinth(x, y, 0.44, 0.36, h)
        _shoe_row(0.12 + h, y - 0.02, ks, rng, 1, x - 0.1, x + 0.1)
    st.turned(st.bag("tote", st.mat("leather", (110, 56, 30)), w=0.34, h=0.26), (0.02, 0.68, 0.12), 0.1)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.75, 0.52, 0.5, 90)
        s.spot(x, 0.75, x, 1.4, 1.3, 70)


@scene(0.5, 1.5)
def sportive(s, rng):
    s.walls((58, 62, 68), (120, 122, 124), side=(52, 56, 62))
    for z in (0.9, 1.22, 1.54, 1.86, 2.18):
        for x in np.linspace(-0.9, 0.9, 6):
            st.box(x - 0.13, x + 0.13, 1.28, 1.5, z - 0.012, z, st.mat("gloss", (236, 236, 234)), 0.003)
        _shoe_row(z, 1.37, ("sneaker",), rng, 6, -1.08, 1.08, False)
    s.room()
    st.bicycle(st.mat("gloss", (186, 36, 34)), (-0.12, 0.6, 0.12), 0.35)
    st.model("football", (0.72, 0.36, 0.12), part="inflated", tall=0.22, paint=None)
    plinth(0.62, 0.7, 0.42, 0.36, 0.46, (232, 230, 226))
    _shoe_row(0.58, 0.68, ("sneaker",), rng, 1, 0.52, 0.72)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.8, 0.6, 0.6, 120, (1, 0.94, 0.86))
        s.spot(x, 0.7, x, 1.45, 1.5, 90, (1, 0.94, 0.86))


@scene(0.5, 1.45)
def borse(s, rng):
    s.walls((54, 66, 60), (96, 72, 52), side=(48, 60, 54))
    pal = ((156, 78, 40), (178, 44, 46), (226, 204, 168), (30, 32, 40), (60, 84, 120), (196, 146, 84), (98, 116, 84))
    for z in (1.02, 1.56, 2.10):
        shelf(-0.98, 0.98, 1.15, 1.45, z, BRASS, 0.016, "metal")
        for i in range(4):
            k = ("tote", "flap", "bucket", "flap")[int(rng.integers(4))]
            st.turned(st.bag(k, st.mat("leather", pal[int(rng.integers(7))]), w=rng.uniform(0.24, 0.32), h=rng.uniform(0.17, 0.23)), (-0.74 + 0.49 * i, 1.29, z), rng.uniform(-0.25, 0.25))
    s.room()
    for x, h, k, c, y in ((-0.58, 0.55, "tote", (168, 84, 42), 0.55), (0.02, 0.32, "flap", (182, 40, 44), 0.42), (0.60, 0.66, "bucket", (228, 208, 172), 0.58)):
        plinth(x, y, 0.38, 0.32, h, (206, 190, 164), kind="marble")
        st.turned(st.bag(k, st.mat("leather", c), w=0.33, h=0.24, d=0.14), (x, y, 0.12 + h), rng.uniform(-0.2, 0.2))
    s.window()
    for x in (-0.75, -0.2, 0.25, 0.8):
        s.spot(x, 0.08, x * 0.8, 0.5, 0.75, 100)
        s.spot(x, 0.7, x, 1.35, 1.5, 85)


@scene(0.42, 1.2)
def orologi(s, rng):
    s.walls((44, 42, 58), (70, 54, 44), side=(40, 38, 52))
    gold, vel = st.mat("gold"), st.mat("velvet", (70, 22, 36))
    for z in (1.15, 1.62, 2.08):
        shelf(-0.9, 0.9, 0.95, 1.2, z, (230, 226, 218), 0.014, "marble")
        for i in range(5):
            x = -0.72 + 0.36 * i
            if (i + int(z * 10)) % 2:
                st.lathe([(0.001, 0), (0.05, 0), (0.05, 0.01), (0.03, 0.02), (0.034, 0.10), (0.001, 0.115)], vel, (x, 1.06, z))
                st.tube([(x + 0.036 * math.cos(a), 1.06 + 0.036 * math.sin(a), z + 0.065) for a in np.arange(40) * st.TAU / 40], 0.010, st.mat("leather", (48, 30, 22)) if i % 3 else gold, 10, closed=True)
                st.lathe([(0.001, 0.008), (0.021, 0.008), (0.023, 0.004), (0.023, -0.004)], gold, (x, 1.016, z + 0.065), 32, (math.pi / 2, 0, 0))
                st.lathe([(0.001, 0.0092), (0.019, 0.0092)], st.mat("ceramic", (246, 244, 236)), (x, 1.016, z + 0.065), 32, (math.pi / 2, 0, 0))
            else:
                st.model("mantel_clock_01" if i % 4 else "alarm_clock_01", (x, 1.06, z), tall=0.17)
    s.room()
    for x, h, y in ((-0.56, 0.78, 0.46), (0.0, 0.95, 0.52), (0.56, 0.70, 0.44)):
        plinth(x, y, 0.34, 0.30, h, (222, 214, 200), kind="marble")
        z = 0.12 + h
        f = st.Field((-0.14, -0.10, -0.01), (0.14, 0.10, 0.34), 0.005)                      # a bust for necklaces
        f.ball((0, 0.02, 0.10), (0.105, 0.05, 0.10), 0.02)
        f.rod((-0.07, 0.02, 0.15), (0.07, 0.02, 0.15), 0.035, 0.035, 0.05)
        f.rod((0, 0.02, 0.16), (0, 0.02, 0.27), 0.040, 0.034, 0.04)
        V, F = f.surface(0, lambda c: c[:, 2] > 0.004)
        st.add("bust", V, F, vel if x else st.mat("velvet", (28, 30, 46)), loc=(x, y, z))
        for k, r in enumerate((0.052, 0.068)):
            st.tube([(x + r * 1.05 * math.sin(a), y + 0.02 - 0.055 * math.cos(a) * (0.9 if k else 0.8) - 0.006, z + 0.185 - 0.055 * (1 + math.cos(a)) * (0.6 + 0.65 * k)) for a in np.linspace(-2.2, 2.2, 40)], 0.003, gold, 8)
        st.lathe([(0.001, 0.008), (0.012, 0), (0.001, -0.01)], st.mat("gloss", (40, 110, 150) if x < 0 else (170, 24, 44)), (x, y - 0.044, z + 0.035), 8, (math.pi / 2, 0, 0))
    for x in (-0.28, 0.28):
        plinth(x, 0.30, 0.22, 0.20, 0.5, (60, 24, 36), kind="velvet")
        for q in (-0.05, 0.05):
            st.tube([(x + q + 0.011 * math.cos(a), 0.28, 0.634 + 0.011 * math.sin(a)) for a in np.arange(24) * st.TAU / 24], 0.0018, gold, 8, closed=True)
            st.lathe([(0.001, 0.006), (0.005, 0.002), (0.001, -0.004)], st.mat("glass", (240, 250, 255)), (x + q, 0.28, 0.650), 8)
    s.window()
    for x in (-0.7, -0.28, 0.0, 0.28, 0.7):
        s.spot(x, 0.08, x * 0.85, 0.46, 1.0, 75, (1, 0.86, 0.68), angle=36)
    for x in (-0.6, 0, 0.6):
        s.spot(x, 0.5, x, 1.1, 1.5, 55)


@scene(0.55, 1.7)
def libri(s, rng):
    s.walls((190, 164, 126), (122, 88, 60))
    for x in (-1.08, 0.0, 1.08):
        st.box(x - 0.018, x + 0.018, 1.42, 1.7, 0.12, 2.55, st.mat("wood", WALNUT))
    for z in (0.42, 0.72, 1.02, 1.32, 1.62, 1.92, 2.22, 2.53):
        for a, b in ((-1.06, -0.02), (0.02, 1.06)):
            shelf(a, b, 1.42, 1.7, z, WALNUT, 0.024)
            if z < 2.5:
                if rng.random() < 0.25:
                    for x in np.linspace(a + 0.12, b - 0.12, 5):
                        q = st.cover(rng, 0.145, 0.215)
                        q.location = (x, 1.50, z + 0.001)
                else:
                    st.books(a + 0.01, b - rng.uniform(0.01, 0.25), 1.46, z, rng, 0.235)
    s.room()
    st.box(-0.80, 0.80, 0.32, 0.86, 0.12, 0.62, st.mat("wood", OAK), 0.006)
    st.box(-0.58, 0.58, 0.56, 0.86, 0.62, 0.84, st.mat("wood", OAK), 0.006)
    for i in range(7):
        q = st.cover(rng, 0.155, 0.23)
        q.location = (-0.46 + 0.155 * i, 0.64, 0.841)
    for i in range(6):
        x = -0.66 + 0.265 * i
        if i % 2:
            q = st.cover(rng, 0.17, 0.245, 0.25)
            q.location = (x, 0.45, 0.621)
        else:
            z = 0.62
            for k in range(int(rng.integers(3, 7))):
                c = ((166, 52, 44), (226, 214, 188), (46, 78, 108), (210, 158, 70), (70, 98, 76), (52, 48, 58))[int(rng.integers(6))]
                t = rng.uniform(0.018, 0.035)
                b = st.box(-0.08, 0.08, -0.115, 0.115, 0, t, st.mat("paper", c), 0.002)
                b.location, b.rotation_euler = (x, 0.44, z + t / 2), (0, 0, rng.uniform(-0.2, 0.2))
                p = st.box(-0.077, 0.081, -0.112, 0.112, 0, t * 0.8, st.mat("paper", (238, 232, 216)), 0)
                p.location, p.rotation_euler = b.location, b.rotation_euler
                z += t
    st.model("desk_lamp_arm_01", (0.92, 0.6, 0.62), 2.4, tall=0.62)
    s.window()
    for x in (-0.75, -0.25, 0.25, 0.75):
        s.spot(x, 0.1, x * 0.8, 0.58, 0.7, 95)
        s.spot(x, 0.75, x, 1.5, 1.5, 85)


@scene(0.5, 1.5)
def pane(s, rng):
    s.walls((226, 206, 172), (150, 116, 82))
    crust = [st.mat("bread", (206, 146, 80)), st.mat("bread", (182, 118, 60)), st.mat("bread", (222, 172, 108), (150, 88, 40))]
    L = [st.loaf(crust[i % 3], *q, seed=i) for i, q in enumerate(((0.30, 0.060, 4), (0.24, 0.070, 3), (0.40, 0.045, 6), (0.17, 0.075, 2)))]
    for k, z in enumerate((1.02, 1.42, 1.82, 2.22)):
        st.box(-1.05, 1.05, 1.14, 1.5, z - 0.03, z, st.mat("wood", OAK), 0.004)
        st.box(-1.05, 1.05, 1.13, 1.145, z, z + 0.04, st.mat("wood", OAK), 0.003)
        x = -0.92
        o = L[k]
        step = (0.155, 0.17, 0.13, 0.19)[k]
        while x < 0.95:
            st.again(o, (x, 1.33, z + 0.05), (0.35, rng.uniform(-0.1, 0.1), math.pi / 2 + rng.uniform(-0.15, 0.15)))
            x += step
    s.room()
    for o in L[:0]:
        pass
    st.box(-0.95, 0.95, 0.26, 0.82, 0.12, 0.66, st.mat("marble", (232, 226, 214)), 0.008)
    for x, name, n in ((-0.62, "croissant", 13), (0.0, "buns", 12), (0.62, "croissant2", 0)):
        st.model("wicker_basket_01", (x, 0.52, 0.66), wide=0.46)
        if name == "croissant":
            for i in range(n):
                st.model("croissant", (x + rng.uniform(-0.14, 0.14), 0.52 + rng.uniform(-0.1, 0.1), 0.72 + 0.022 * (i // 4)), rng.uniform(0, 6), wide=0.17, tilt=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)))
        elif name == "buns":
            for i in range(n):
                st.model("hamburger_buns", (x + rng.uniform(-0.14, 0.14), 0.52 + rng.uniform(-0.1, 0.1), 0.72 + 0.03 * (i // 4)), rng.uniform(0, 6), wide=0.12, part="_0%d" % (i % 3 + 1))
        else:
            for i in range(6):
                st.again(L[2], (x - 0.12 + 0.05 * i, 0.56, 0.86), (-1.15, 0, math.pi / 2 + rng.uniform(-0.12, 0.12)))
    st.model("carrot_cake", (0.31, 0.38, 0.66), 0.4, wide=0.22)
    st.turned(st.cake(rng, 0.10, 0.07, (150, 92, 50), (190, 120, 60), False), (-0.30, 0.37, 0.66))
    s.window()
    for o in L:
        bpy.data.objects.remove(o)
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.8, 0.52, 0.75, 95, (1, 0.76, 0.5))
        s.spot(x, 0.7, x, 1.35, 1.5, 80, (1, 0.76, 0.5))


@scene(0.5, 1.5)
def dolci(s, rng):
    s.walls((232, 208, 200), (206, 196, 186))
    for z in (1.12, 1.62, 2.12):
        shelf(-1.0, 1.0, 1.18, 1.5, z, (246, 244, 240), 0.02, "marble")
        for i in range(5):
            x = -0.8 + 0.4 * i
            c = ((196, 60, 78), (250, 240, 224), (116, 66, 40), (236, 178, 188), (170, 196, 160))[int(rng.integers(5))]
            if i % 2:
                for k in range(3):                                             # boxes of chocolates with a ribbon
                    t = 0.07
                    st.box(x - 0.1 + 0.01 * k, x + 0.1 - 0.01 * k, 1.24 + 0.01 * k, 1.42, z + t * k, z + t * (k + 1) - 0.003, st.mat("paper", c if k % 2 else (244, 236, 222)), 0.003)
                    st.box(x - 0.011, x + 0.011, 1.238 + 0.01 * k, 1.424, z + t * k, z + t * (k + 1) - 0.001, st.mat("gold"), 0.001)
            else:
                st.stand((x, 1.34, z), 0.12, 0.10)
                st.turned(st.cake(rng, 0.095, 0.075, c, (160, 40, 48)), (x, 1.34, z + 0.105))
    s.room()
    st.box(-0.95, 0.95, 0.28, 0.80, 0.12, 0.60, st.mat("gloss", (244, 236, 232)), 0.01)
    for x, h, r, kind in ((-0.66, 0.30, 0.17, "straw"), (-0.20, 0.14, 0.15, "cake"), (0.24, 0.34, 0.16, "carrot"), (0.68, 0.18, 0.17, "cake2")):
        st.stand((x, 0.55, 0.60), r, h, st.mat("gold") if kind == "cake" else None)
        z = 0.605 + h
        if kind == "straw":
            st.model("strawberry_chocolate_cake", (x, 0.55, z), 0.3, wide=0.28)
        elif kind == "carrot":
            st.model("carrot_cake", (x, 0.55, z), 0.3, wide=0.26)
        else:
            st.turned(st.cake(rng, 0.13, 0.10, (250, 242, 232) if kind == "cake" else (104, 58, 34), (170, 32, 46) if kind == "cake" else (70, 36, 22)), (x, 0.55, z))
    mac = [st.lathe([(0.001, 0), (0.020, 0.001), (0.022, 0.008), (0.019, 0.010), (0.019, 0.014), (0.022, 0.016), (0.019, 0.024), (0.001, 0.027)], st.mat("ceramic", c), (0, 0, 0), 24)
           for c in ((236, 160, 176), (176, 206, 150), (240, 214, 130), (150, 98, 62), (196, 168, 214))]
    for i in range(30):
        st.again(mac[i // 2 % 5], (-0.87 + 0.06 * i, 0.345 + 0.05 * (i % 2), 0.60))
    for o in mac:
        bpy.data.objects.remove(o)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.52, 0.75, 85, (1, 0.86, 0.72))
        s.spot(x, 0.7, x, 1.35, 1.6, 75, (1, 0.86, 0.72))


@scene(0.55, 1.6)
def fiori(s, rng):
    s.walls((206, 214, 196), (140, 134, 122), side=(196, 206, 186))
    for z in (1.15, 1.75):
        shelf(-1.0, 1.0, 1.28, 1.6, z, OAK)
    for i in range(5):
        st.bouquet((-0.8 + 0.4 * i, 1.44, 1.15), ((244, 240, 232), (236, 178, 190), (238, 198, 84), (200, 60, 70), (176, 140, 206))[i], rng, "rose" if i % 2 else "daisy", 14, 0.10, 0.30)
    for i, n in enumerate(("potted_plant_04", "potted_plant_02", "potted_plant_04", "ceramic_vase_02", "potted_plant_02")):
        st.model(n, (-0.8 + 0.4 * i, 1.44, 1.75), rng.uniform(0, 6), tall=0.34)
    s.room()
    clay, zinc, white = st.mat("plaster", (176, 100, 66)), st.mat("metal", (150, 154, 156)), st.mat("ceramic", (238, 236, 230))
    for x, y, z, c, k, n, r, h, p in ((-0.74, 0.62, 0.45, ((206, 44, 60), (222, 84, 92)), "rose", 26, 0.15, 0.42, zinc), (-0.30, 0.72, 0.62, ((250, 246, 240), (244, 214, 206)), "rose", 26, 0.15, 0.44, white),
                                    (0.20, 0.74, 0.50, ((244, 196, 66), (240, 148, 52)), "daisy", 24, 0.15, 0.42, zinc), (0.70, 0.64, 0.42, ((180, 116, 196), (226, 170, 214)), "daisy", 26, 0.15, 0.42, clay),
                                    (-0.50, 0.34, 0.12, ((240, 156, 176), (250, 226, 226)), "rose", 24, 0.14, 0.38, clay), (0.02, 0.36, 0.12, ((226, 90, 52), (244, 180, 80)), "rose", 24, 0.14, 0.36, zinc),
                                    (0.50, 0.34, 0.12, ((250, 248, 244), (250, 236, 190)), "daisy", 24, 0.14, 0.38, white)):
        if z > 0.2:
            st.box(x - 0.19, x + 0.19, y - 0.17, y + 0.17, 0.12, z, st.mat("wood", OAK), 0.004)
        st.bouquet((x, y, z), c, rng, k, n, r, h, potm=p)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.55, 0.7, 120, (1, 0.93, 0.82))
        s.spot(x, 0.8, x, 1.5, 1.5, 85, (1, 0.93, 0.82))


def glasses(loc, c, turn=0.0, tint=None):
    m, r = st.mat("gloss", c), 0.024
    o = []
    for q in (-1, 1):
        o.append(st.tube([(q * 0.033 + r * 1.08 * math.cos(a), 0, 0.024 + r * 0.92 * math.sin(a)) for a in np.arange(28) * st.TAU / 28], 0.0026, m, 8, closed=True))
        o.append(st.lathe([(0.001, 0), (r * 0.98, 0)], st.mat("gloss", tint) if tint else st.mat("glass", (225, 235, 240)), (q * 0.033, 0, 0.024), 24, (math.pi / 2, 0, 0)))
        o.append(st.tube(st.smooth_line([(q * 0.059, 0, 0.034), (q * 0.064, 0.02, 0.034), (q * 0.066, 0.10, 0.032), (q * 0.064, 0.135, 0.012)], 5), 0.0022, m, 8))
    o.append(st.tube(st.smooth_line([(-0.009, 0, 0.030), (0, -0.002, 0.036), (0.009, 0, 0.030)], 4), 0.0024, m, 8))
    return st.turned(st.join(o), loc, turn)


@scene(0.45, 1.2)
def occhiali(s, rng):
    s.walls((230, 234, 236), (166, 168, 168))
    pal = ((34, 34, 38), (112, 62, 36), (40, 70, 116), (168, 46, 48), (196, 160, 90), (70, 90, 70))
    for z in (0.86, 1.12, 1.38, 1.64, 1.90, 2.16):
        st.box(-0.98, 0.98, 1.02, 1.2, z - 0.01, z, st.mat("gloss", (250, 250, 250)), 0.003)
        st.box(-0.98, 0.98, 1.19, 1.2, z + 0.005, z + 0.02, st.mat("glow", (236, 244, 255), scale=5.0), 0)
        for i in range(8):
            glasses((-0.84 + 0.24 * i, 1.07, z + 0.001), pal[int(rng.integers(6))], rng.uniform(-0.2, 0.2), (40, 44, 48) if rng.random() < 0.3 else None).scale = (1.35,) * 3
    s.room()
    for x, h, y in ((-0.62, 0.62, 0.50), (0.0, 0.86, 0.54), (0.62, 0.50, 0.48)):
        plinth(x, y, 0.40, 0.32, h, (246, 246, 244), kind="gloss")
        for q in (-0.1, 0.1):
            g = glasses((x + q, y - 0.06, 0.122 + h), pal[int(rng.integers(6))], -q * 2, (52, 40, 34) if q < 0 else None)
            g.scale = (1.35,) * 3
    f = st.Field((-0.13, -0.16, -0.01), (0.13, 0.14, 0.48), 0.006)                                  # a head that wears a pair
    f.ball((0, -0.012, 0.32), (0.078, 0.096, 0.122), 0.02)
    f.ball((0, -0.035, 0.262), (0.054, 0.064, 0.062), 0.03)
    f.rod((0, 0.02, 0.02), (0, 0.01, 0.22), 0.055, 0.046, 0.04)
    f.rod((0, -0.108, 0.325), (0, -0.118, 0.30), 0.008, 0.012, 0.02)
    V, F = f.surface(0, lambda c: c[:, 2] > 0.004)
    st.add("head", V, F, st.mat("gloss", (236, 232, 226)), loc=(0.0, 0.62, 0.98))
    glasses((0, 0.512, 1.30), (30, 30, 34), 0, (36, 38, 42)).scale = (1.2,) * 3
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.08, x * 0.85, 0.5, 0.8, 70, (1, 0.96, 0.9))
        s.spot(x, 0.5, x, 1.15, 1.4, 50, (1, 0.96, 0.9))


@scene(0.65, 2.0)
def lampade(s, rng):
    s.walls((96, 84, 76), (106, 78, 56), side=(88, 76, 70))
    frame_on_wall(s, scenery(rng, 300, 200), -0.55, 1.75, 0.8, 0.54, rim=BRASS)
    st.model("modern_wooden_cabinet", (0.1, 1.72, 0.12), wide=1.9)
    st.model("brass_vase_01", (0.75, 1.72, 0.65), tall=0.5)
    st.model("industrial_pipe_lamp", (-0.35, 1.68, 0.65), 0.4, tall=0.42)
    s.room()
    pendant(s, -0.72, 0.60, 2.05, 0.20, BRASS, 34)
    pendant(s, -0.25, 0.80, 1.68, 0.13, (40, 62, 60), 24, "cone")
    pendant(s, 0.20, 0.55, 2.25, 0.12, WHITE, 20, "globe")
    pendant(s, 0.68, 0.72, 1.90, 0.22, (150, 52, 40), 34)
    st.model("mid_century_lounge_chair", (-0.38, 0.70, 0.12), 0.5, tall=1.0)
    st.model("side_table_tall_01", (0.48, 0.66, 0.12), tall=0.62)
    st.model("desk_lamp_arm_01", (0.48, 0.66, 0.74), 2.6, tall=0.55)
    s.window()
    s.spot(-0.5, 0.15, -0.38, 0.7, 0.5, 110)
    s.spot(0.5, 0.15, 0.45, 0.7, 0.6, 80)
    s.spot(0.0, 1.0, -0.4, 2.0, 1.6, 70)


@scene(0.75, 2.4)
def mobili(s, rng):
    s.walls((220, 214, 204), (164, 124, 84), side=(212, 206, 196))
    for x, k in ((-0.78, "hanging_picture_frame_02"), (0.1, "fancy_picture_frame_02")):
        st.model(k, (x, 2.34, 1.45), wide=0.7)
    st.model("potted_plant_01", (0.98, 1.95, 0.12), tall=1.5)
    st.model("painted_wooden_cabinet", (-0.75, 2.05, 0.12), tall=1.1)
    st.model("antique_ceramic_vase_01", (-0.75, 2.0, 1.22), tall=0.34)
    s.room()
    st.box(-1.1, 1.1, 0.25, 1.45, 0.12, 0.132, st.mat("knit", (182, 170, 150), scale=4), 0.004)
    st.model("sofa_02", (-0.12, 1.02, 0.132), wide=1.65)
    st.model("throw_pillows_01", (-0.55, 0.92, 0.55), 0.2, wide=0.50)
    st.model("modern_coffee_table_01", (0.12, 0.45, 0.132), math.pi / 2, tall=0.33)
    st.model("ceramic_vase_04", (0.3, 0.45, 0.462), tall=0.26)
    q = st.folded([(170, 60, 50), (230, 220, 200)], rng, 0.2, 0.15, "paper")
    st.turned(q, (-0.08, 0.45, 0.462), 0.3)
    st.model("hanging_industrial_lamp", (0.82, 0.7, 2.1), tall=1.08)
    s.window()
    for x in (-0.8, -0.2, 0.4):
        s.spot(x, 0.15, x * 0.8, 0.85, 0.6, 130)
    s.spot(0.82, 0.6, 0.6, 0.8, 0.4, 90, lamp=False)
    for x in (-0.6, 0.6):
        s.spot(x, 1.4, x, 2.3, 1.4, 90)


@scene(0.75, 2.4)
def poltrone(s, rng):
    s.walls((56, 74, 78), (126, 92, 62), side=(50, 66, 70))
    st.model("fancy_picture_frame_02", (0.0, 2.34, 1.35), wide=0.9)
    st.model("brass_candleholders", (-0.85, 2.0, 0.85), tall=0.55, part="candleholder_01")
    st.model("small_wooden_table_01", (-0.80, 2.0, 0.12), tall=0.73)
    st.model("small_wooden_table_01", (0.85, 2.0, 0.12), tall=0.73)
    st.model("ceramic_vase_02", (0.85, 2.0, 0.85), tall=0.4)
    st.model("Chandelier_01", (0.0, 1.5, 2.1), tall=1.0)
    s.room()
    st.model("GreenChair_01", (-0.50, 0.72, 0.12), 0.35, tall=1.08)
    st.model("ArmChair_01", (0.52, 0.78, 0.12), -0.4, tall=1.05)
    st.model("side_table_tall_01", (0.02, 0.62, 0.12), tall=0.64)
    st.model("antique_ceramic_vase_01", (0.02, 0.62, 0.76), tall=0.38)
    s.window()
    for x in (-0.7, 0.0, 0.7):
        s.spot(x, 0.15, x * 0.75, 0.75, 0.6, 140)
    for x in (-0.8, 0.0, 0.8):
        s.spot(x, 1.4, x, 2.3, 1.4, 90)


def label_picture(rng, c, w=96, h=140, kind=0):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), c)
    d = ImageDraw.Draw(im)
    lite = tuple(min(255, int(v * 0.35 + 165)) for v in c)
    other = tuple(int(v) for v in np.roll(c, 1))
    k = int(rng.integers(4))
    if k == 0:
        d.ellipse([w * 0.14, h * 0.34, w * 0.86, h * 0.34 + w * 0.72], fill=lite)
    elif k == 1:
        d.rectangle([0, h * 0.5, w, h], fill=lite)
        d.ellipse([w * 0.3, h * 0.55, w * 0.7, h * 0.55 + w * 0.4], fill=other)
    elif k == 2:
        d.polygon([(0, h * 0.75), (w, h * 0.4), (w, h), (0, h)], fill=other)
    else:
        d.rectangle([w * 0.1, h * 0.1, w * 0.9, h * 0.9], outline=lite, width=4)
    d.rectangle([w * 0.12, h * 0.10, w * 0.88, h * 0.22], fill=lite if k != 3 else other)
    d.rectangle([w * 0.2, h * 0.25, w * 0.7, h * 0.29], fill=lite)
    return im


PACKS = ((196, 40, 44), (240, 182, 40), (44, 96, 160), (76, 140, 70), (236, 232, 222), (226, 112, 40), (120, 60, 120), (60, 160, 170), (150, 90, 50))


def goods_shelf(x0, x1, y, z, h, rng, sort=None, facings=3):
    """Packets, tins and bottles in rows, several of the same side by side."""
    x = x0
    while x < x1 - 0.05:
        k = sort or ("box", "tin", "bottle", "box", "bag")[int(rng.integers(5))]
        c = PACKS[int(rng.integers(len(PACKS)))]
        n = int(rng.integers(2, facings + 3))
        if k in ("box", "bag"):
            w, t = rng.uniform(0.06, 0.14), h * rng.uniform(0.6, 0.86)
            p = st.picture(label_picture(rng, c), 0.35)
            for _ in range(n):
                if x + w > x1:
                    break
                st.box(x + 0.002, x + w - 0.002, y + 0.003, y + 0.16, z, z + t, st.mat("paper", tuple(int(v * 0.85) for v in c)), 0.006 if k == "bag" else 0.001)
                st.plane(x + 0.003, x + w - 0.003, z + 0.001, z + t - 0.001, y + 0.001, p)
                x += w
        else:
            r = rng.uniform(0.030, 0.042)
            t = h * (rng.uniform(0.38, 0.5) if k == "tin" else rng.uniform(0.72, 0.9))
            body = st.mat("gloss", c)
            lab = tuple(min(255, int(v * 0.3 + 170)) for v in c)
            if k == "tin":
                o = st.join([st.lathe([(0.001, 0), (r, 0), (r, t), (r * 0.94, t), (0.001, t - 0.003)], st.mat("metal", (200, 200, 200)), n=24), st.lathe([(r + 0.0006, t * 0.08), (r + 0.0006, t * 0.92)], body, n=24),
                             st.lathe([(r + 0.001, t * 0.3), (r + 0.001, t * 0.66)], st.mat("paper", lab), n=24)])
            else:
                o = st.join([st.lathe([(0.001, 0), (r, 0.004), (r, t * 0.62), (r * 0.4, t * 0.82), (r * 0.38, t)], body, n=24), st.lathe([(r * 0.44, t * 0.9), (r * 0.44, t * 1.01), (0.001, t * 1.01)], st.mat("plain", lab), n=16),
                             st.lathe([(r + 0.0008, t * 0.15), (r + 0.0008, t * 0.5)], st.mat("paper", lab), n=24)])
            for i in range(n):
                if x + 2 * r > x1:
                    break
                for dy in (0, 2 * r + 0.004):
                    st.again(o, (x + r, y + r + 0.004 + dy, z), (0, 0, rng.uniform(-0.3, 0.3)))
                x += 2 * r + 0.004
            bpy.data.objects.remove(o)
        x += 0.006


def rack(x0, x1, y, zs, rng, c=(236, 236, 232), sort=None, top=2.35, deep=0.34, price=True):
    st.box(x0, x1, y + deep - 0.01, y + deep, 0.12, top, st.mat("plain", tuple(int(v * 0.92) for v in c)), 0.002)
    for x in (x0, x1):
        st.box(x - 0.012, x + 0.012, y, y + deep, 0.12, top, st.mat("plain", c), 0.002)
    for z, z2 in zip(zs, list(zs[1:]) + [top]):
        st.box(x0, x1, y, y + deep, z - 0.022, z, st.mat("plain", c), 0.002)
        if price:
            st.box(x0, x1, y - 0.006, y, z - 0.028, z + 0.008, st.mat("plain", (246, 246, 244)), 0)
            for q in np.arange(x0 + 0.08, x1 - 0.05, 0.16):
                st.box(q, q + 0.045, y - 0.008, y - 0.006, z - 0.022, z + 0.004, st.mat("paper", (250, 214, 60) if rng.random() < 0.25 else (255, 255, 255)), 0)
        goods_shelf(x0 + 0.02, x1 - 0.02, y + 0.02, z, (z2 - z) * 0.86, rng, sort)


@scene(0.7, 2.3)
def supermercato(s, rng):
    s.walls((236, 236, 232), (198, 196, 190), side=(232, 232, 228))
    rack(-1.45, 1.45, 1.94, (0.30, 0.68, 1.04, 1.38, 1.70, 2.02), rng)
    for x in (-0.75, 0.75):
        st.box(x - 0.55, x + 0.55, 1.1, 1.22, 3.06, 3.10, st.mat("glow", (244, 250, 255), scale=9.0), 0.002)
    s.room()
    for x, k, n in ((-0.64, "food_apple_01", 40), (0.0, "lemon", 44), (0.64, "orange", 40)):
        st.box(x - 0.30, x + 0.30, 0.45, 0.95, 0.12, 0.58, st.mat("wood", OAK), 0.004)
        st.model("wooden_crate_01", (x, 0.68, 0.58), wide=0.58, part="crate_01")
        for i in range(n):
            u, v = x + rng.uniform(-0.23, 0.23), 0.68 + rng.uniform(-0.1, 0.1)
            z = 0.72 + 0.055 * (i // 16)
            if k == "orange":
                if "orange" not in st._loaded:
                    f = st.lathe([(0.001, 0), (0.016, 0.004), (0.031, 0.018), (0.037, 0.037), (0.031, 0.056), (0.016, 0.070), (0.001, 0.073)], st.mat("leather", (234, 124, 22)), n=24)
                    st._loaded["orange"] = f
                    f.location = (x, 0.68, 0.86)
                else:
                    st.again(st._loaded["orange"], (u, v, z), (rng.uniform(0, 3), rng.uniform(0, 3), 0))
            else:
                st.model(k, (u, v, z), rng.uniform(0, 6), tall=0.072, tilt=(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)))
    st._loaded.pop("orange")
    s.window()
    s.panel(0, 0.6, 3.12, 2.4, 0.3, 90, (0.96, 0.98, 1.0))
    s.panel(0, 1.5, 3.12, 2.4, 0.3, 90, (0.96, 0.98, 1.0))


@scene(0.55, 1.8)
def alimentari(s, rng):
    s.walls((222, 206, 176), (134, 98, 68))
    rack(-1.05, 1.05, 1.46, (0.95, 1.28, 1.60, 1.92), rng, WALNUT, top=2.25, price=False)
    s.room()
    st.box(-0.95, 0.95, 0.30, 0.90, 0.12, 0.52, st.mat("wood", WALNUT), 0.006)
    st.model("wicker_basket_01", (-0.66, 0.56, 0.52), wide=0.48)
    for i in range(16):
        st.model("food_pears_asian_01", (-0.66 + rng.uniform(-0.16, 0.16), 0.56 + rng.uniform(-0.1, 0.1), 0.58 + 0.05 * (i // 8)), rng.uniform(0, 6), tall=0.10, part="01_a")
    wheel = st.mat("bread", (232, 186, 96), (196, 140, 62))
    for z, r in ((0.52, 0.19), (0.625, 0.17), (0.73, 0.13)):
        st.lathe([(0.001, 0), (r * 0.97, 0), (r, 0.012), (r, 0.088), (r * 0.97, 0.1), (0.001, 0.1)], wheel, (-0.12, 0.60, z), 64)
    st.model("wooden_cutting_board", (0.36, 0.50, 0.52), 0.2, wide=0.48)
    for i in range(5):
        o = st.loaf(st.mat("bread", (126, 44, 36), (80, 26, 22)), 0.22, 0.026, 0, i)
        st.turned(o, (0.24 + 0.055 * i, 0.50, 0.56), 1.4 + rng.uniform(-0.2, 0.2))
    for i in range(4):
        b = st.bottle(st.mat("gloss", (26, 40, 24)) if i % 2 else st.mat("gloss", (70, 74, 20)), 0.30, kind=("bordeaux", "spirit")[i % 2])
        st.turned(b, (0.62 + 0.095 * i, 0.68 - 0.05 * (i % 2), 0.52))
    for i in range(6):                                                                  # hams and sausages on a bar
        x = -0.75 + 0.3 * i
        st.tube([(x, 0.72, 2.45), (x, 0.72, 2.28)], 0.002, st.mat("cloth", (220, 210, 190)), 6)
        if i % 2:
            o = st.lathe([(0.001, 0.0), (0.035, 0.02), (0.085, 0.12), (0.10, 0.22), (0.07, 0.36), (0.03, 0.46), (0.02, 0.50), (0.001, 0.51)], st.mat("bread", (150, 72, 48), (96, 40, 30)), (x, 0.72, 1.78))
        else:
            st.tube(st.smooth_line([(x - 0.02, 0.72, 2.28), (x - 0.05, 0.72, 2.0), (x, 0.72, 1.86), (x + 0.05, 0.72, 2.0), (x + 0.02, 0.72, 2.28)]), 0.021, st.mat("bread", (150, 54, 44), (98, 34, 28)), 14)
    st.tube([(-1.0, 0.72, 2.45), (1.0, 0.72, 2.45)], 0.014, st.mat("metal", (160, 160, 160)))
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.56, 0.65, 100, (1, 0.78, 0.54))
        s.spot(x, 0.8, x, 1.55, 1.5, 85, (1, 0.78, 0.54))


@scene(0.55, 1.7)
def enoteca(s, rng):
    s.walls((92, 62, 52), (88, 60, 42), side=(82, 54, 46))
    glass = [st.mat("gloss", c) for c in ((22, 34, 22), (40, 16, 18), (70, 76, 30), (18, 20, 18))]
    B = [st.bottle(glass[i % 4], 0.30, label=((238, 230, 210), (226, 210, 176), (40, 36, 40), (246, 244, 238))[i % 4], cap=((120, 24, 32), (30, 30, 34), (190, 150, 70), (36, 70, 52))[(i * 3) % 4], kind=("bordeaux", "burgundy", "bordeaux", "burgundy")[i % 4]) for i in range(8)]
    for z in (0.62, 1.02, 1.42, 1.82, 2.22):
        shelf(-1.05, 1.05, 1.44, 1.7, z, WALNUT)
        st.box(-1.05, 1.05, 1.68, 1.69, z + 0.36, z + 0.37, st.mat("glow", (255, 190, 110), scale=8.0), 0)
        for i in range(20):
            if rng.random() < 0.94:
                st.again(B[(i // 3 + int(z * 9)) % 8], (-0.98 + 0.103 * i, 1.55, z), (0, 0, rng.uniform(-0.2, 0.2)))
    s.room()
    st.model("wine_barrel_01", (-0.46, 0.66, 0.12), tall=0.86)
    for i, (x, y) in enumerate(((-0.62, 0.62), (-0.48, 0.55), (-0.34, 0.66))):
        st.again(B[i * 2], (x, y, 0.98), (0, 0, 0))
    for x in (-0.30, -0.56):
        st.lathe([(0.001, 0), (0.033, 0.001), (0.032, 0.004), (0.004, 0.010), (0.004, 0.09), (0.022, 0.105), (0.040, 0.14), (0.036, 0.20), (0.0345, 0.20), (0.038, 0.14), (0.020, 0.107), (0.001, 0.097)], st.mat("glass", (250, 250, 250)), (x, 0.82, 0.98), 32)
    st.model("wooden_crate_01", (0.48, 0.70, 0.12), wide=0.8, part="crate_01")
    st.model("wooden_crate_01", (0.46, 0.72, 0.42), 0.12, wide=0.74, part="crate_01")
    for i in range(6):
        st.again(B[(i * 3 + 1) % 8], (0.18 + 0.11 * i, 0.72, 0.50), (0.06, 0, rng.uniform(-0.3, 0.3)))
    for i in range(3):
        st.again(B[i + 2], (0.26 + 0.2 * i, 0.32, 0.158), (math.pi / 2, 0, 0.25 - 0.2 * i))
    s.window()
    for o in B:
        bpy.data.objects.remove(o)
    for x in (-0.8, -0.3, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.8, 0.64, 0.8, 110, (1, 0.74, 0.48))
        s.spot(x, 0.8, x, 1.6, 1.4, 60, (1, 0.74, 0.48))


@scene(0.8, 2.6)
def bar(s, rng):
    s.walls((98, 70, 54), (92, 70, 54), side=(112, 84, 64))
    st.box(-1.45, 1.45, 1.75, 2.15, 0.12, 1.20, st.mat("wood", WALNUT), 0.01)
    st.box(-1.48, 1.48, 1.70, 2.18, 1.20, 1.245, st.mat("marble", (226, 222, 214)), 0.006)
    for z in (1.45, 1.82, 2.19):
        shelf(-1.1, 1.1, 2.38, 2.6, z, WALNUT)
        st.box(-1.1, 1.1, 2.58, 2.59, z + 0.01, z + 0.03, st.mat("glow", (255, 196, 120), scale=9.0), 0)
        x = -1.02
        while x < 1.02:
            c = ((30, 60, 34), (150, 70, 24), (206, 200, 190), (110, 24, 26), (196, 140, 44), (36, 50, 90))[int(rng.integers(6))]
            b = st.bottle(st.mat("gloss", c), rng.uniform(0.25, 0.32), rng.uniform(0.033, 0.042), ((238, 230, 210), (40, 36, 40), (226, 190, 90))[int(rng.integers(3))], kind=("spirit", "bordeaux")[int(rng.integers(2))])
            b.location = (x, 2.48, z)
            x += rng.uniform(0.09, 0.13)
    st.box(0.45, 1.05, 1.82, 2.12, 1.245, 1.60, st.mat("metal", (206, 206, 208)), 0.02)                            # the coffee machine
    st.box(0.50, 1.00, 1.80, 1.83, 1.40, 1.46, st.mat("gloss", BLACK), 0.004)
    for x in (0.62, 0.88):
        st.tube([(x, 1.80, 1.40), (x, 1.70, 1.37)], 0.011, st.mat("gloss", BLACK))
    for i in range(7):
        st.lathe([(0.001, 0), (0.022, 0), (0.036, 0.05), (0.034, 0.05), (0.02, 0.005)], st.mat("ceramic", (246, 246, 242)), (0.50 + 0.082 * i, 1.97, 1.60), 20)
    for x in (-0.8, 0.0, 0.8):
        pendant(s, x, 1.85, 1.95, 0.13, BRASS, 26)
    s.room()
    st.model("round_wooden_table_01", (-0.10, 0.80, 0.12), wide=0.74)
    for x, a in ((-0.72, 1.35), (0.60, -1.7)):
        st.model("dining_chair_02", (x, 0.84, 0.12), a, tall=0.92)
    for x in (-0.22, 0.05):
        st.lathe([(0.001, 0), (0.06, 0.004), (0.064, 0.012), (0.03, 0.006), (0.001, 0.006)], st.mat("ceramic", WHITE), (x, 0.72, 0.66), 32)
        st.lathe([(0.001, 0.008), (0.022, 0.008), (0.037, 0.055), (0.035, 0.055), (0.02, 0.014)], st.mat("ceramic", WHITE), (x, 0.72, 0.66), 24)
    st.model("bar_chair_round_01", (-0.95, 1.35, 0.12), tall=0.78)
    s.window()
    s.spot(-0.3, 0.2, -0.1, 0.8, 0.6, 90, (1, 0.72, 0.46))
    s.spot(0.5, 0.2, 0.4, 0.9, 0.4, 80, (1, 0.72, 0.46))
    s.spot(-0.6, 1.0, -0.6, 2.0, 0.9, 70, (1, 0.72, 0.46))


@scene(0.8, 2.6)
def ristorante(s, rng):
    s.walls((226, 214, 192), (116, 82, 58), side=(206, 190, 164))
    st.box(-1.5, 1.5, 2.56, 2.6, 0.12, 1.10, st.mat("wood", WALNUT), 0.004)
    for x, k in ((-0.8, "hanging_picture_frame_02"), (0.75, "hanging_picture_frame_03")):
        st.model(k, (x, 2.55, 1.35), tall=0.62)
    cloth = st.mat("cloth", (246, 244, 238))

    def table(x, y, z=0.12):
        r = 0.40
        st.lathe([(0.001, 0.76), (r, 0.76), (r + 0.008, 0.752), (r + 0.02, 0.66), (r + 0.045, 0.48)], cloth, (x, y, z), 96, wave=lambda a, k: 1 + 0.045 * max(0, k - 0.55) * math.sin(9 * a + x * 7))
        st.tube([(x, y, z), (x, y, z + 0.74)], 0.035, st.mat("wood", WALNUT))
        for a in (0.3, 0.3 + math.pi):
            u, v = x + 0.24 * math.cos(a), y + 0.24 * math.sin(a)
            st.lathe([(0.001, 0.004), (0.085, 0.006), (0.125, 0.018), (0.127, 0.020), (0.085, 0.010), (0.001, 0.008)], st.mat("ceramic", WHITE), (u, v, z + 0.76), 48)
            st.lathe([(0.001, 0), (0.030, 0.001), (0.004, 0.010), (0.004, 0.09), (0.036, 0.14), (0.032, 0.20), (0.031, 0.20), (0.034, 0.14), (0.001, 0.095)], st.mat("glass", (250, 250, 250)), (x + 0.16 * math.cos(a + 1.1), y + 0.16 * math.sin(a + 1.1), z + 0.76), 28)
        st.lathe([(0.001, 0), (0.03, 0), (0.036, 0.05), (0.033, 0.05), (0.028, 0.006)], st.mat("glow", (255, 190, 110), scale=3.0), (x, y, z + 0.76), 24)
    table(0.75, 1.95)
    table(-0.75, 1.95)
    for x in (-1.1, -0.35, 0.35, 1.1):
        st.model("dining_chair_02", (x, 1.95, 0.12), math.pi / 2 if x in (-1.1, 0.35) else -math.pi / 2, tall=0.94)
    for x in (-0.75, 0.75):
        pendant(s, x, 1.95, 1.75, 0.17, BRASS, 34)
    s.room()
    table(0.0, 0.80)
    st.model("dining_chair_02", (-0.66, 0.84, 0.12), math.pi / 2, tall=0.94)
    st.model("dining_chair_02", (0.66, 0.84, 0.12), -math.pi / 2, tall=0.94)
    pendant(s, 0, 0.80, 1.80, 0.18, BRASS, 42)
    st.model("potted_plant_01", (1.12, 0.5, 0.12), tall=1.25)
    s.window()
    s.spot(0, 0.15, 0, 0.8, 0.8, 70, (1, 0.74, 0.48))


@scene(0.6, 1.9)
def farmacia(s, rng):
    s.walls((226, 238, 232), (196, 200, 198), side=(220, 234, 228))
    for x0, x1 in ((-1.45, -0.50), (-0.46, 0.46), (0.50, 1.45)):
        rack(x0, x1, 1.58, (0.80, 1.08, 1.36, 1.64, 1.92), rng, (250, 252, 251), "box", 2.22, 0.30)
    st.box(-1.45, 1.45, 1.56, 1.9, 2.26, 2.52, st.mat("gloss", (36, 140, 92)), 0.004)
    for u, v in ((0.16, 0.05), (0.05, 0.16)):
        st.box(-u / 2, u / 2, 1.55, 1.56, 2.39 - v / 2, 2.39 + v / 2, st.mat("glow", (255, 255, 255), scale=3.0), 0)
    s.room()
    for x, h, w in ((-0.66, 0.42, 0.50), (0.0, 0.68, 0.50), (0.66, 0.34, 0.50)):
        plinth(x, 0.58, w, 0.40, h, (250, 250, 248), kind="gloss")
        z = 0.12 + h
        c = ((120, 190, 170), (238, 176, 150), (110, 150, 200))[int(x * 2 + 1.4) % 3]
        for i in range(3):
            t = (0.20, 0.26, 0.17)[i]
            o = [st.lathe([(0.001, 0), (0.036, 0.002), (0.036, t * 0.75), (0.014, t * 0.86), (0.014, t)], st.mat("gloss", (250, 250, 248)), n=28), st.lathe([(0.0366, t * 0.2), (0.0366, t * 0.56)], st.mat("paper", c), n=28),
                 st.lathe([(0.017, t * 0.88), (0.017, t * 1.08), (0.001, t * 1.08)], st.mat("gloss", c), n=20)]
            st.join(o).location = (x - 0.14 + 0.095 * i, 0.54 + 0.05 * (i % 2), z)
        p = st.picture(label_picture(rng, c), 0.3)
        st.box(x + 0.12, x + 0.22, 0.52, 0.58, z, z + 0.17, st.mat("paper", c), 0.002)
        st.plane(x + 0.121, x + 0.219, z + 0.001, z + 0.169, 0.518, p)
    frame_on_wall(s, scenery(rng, 200, 300, "hills"), 0.0, 1.75, 0.55, 0.80, 0.95, WHITE)
    s.window()
    s.panel(0, 0.4, 3.1, 2.4, 0.25, 60, (0.94, 1.0, 0.98))
    s.panel(0, 1.2, 3.1, 2.4, 0.25, 70, (0.94, 1.0, 0.98))
    for x in (-0.66, 0, 0.66):
        s.spot(x, 0.1, x, 0.58, 0.7, 60, (1, 0.97, 0.92))


@scene(0.8, 2.3)
def parrucchiere(s, rng):
    s.walls((224, 218, 212), (150, 146, 142), side=(216, 210, 204))
    for x in (-0.72, 0.72):
        st.box(x - 0.36, x + 0.36, 2.25, 2.3, 0.92, 2.35, st.mat("gloss", BLACK), 0.01)
        st.box(x - 0.33, x + 0.33, 2.24, 2.25, 0.95, 2.32, st.mat("mirror"), 0)
        for q in (-0.35, 0.35):
            st.box(x + q - 0.012, x + q + 0.012, 2.235, 2.25, 0.95, 2.32, st.mat("glow", (255, 244, 226), scale=10.0), 0)
        st.box(x - 0.42, x + 0.42, 1.98, 2.3, 0.86, 0.90, st.mat("marble", (238, 236, 232)), 0.004)
        goods_shelf(x - 0.34, x - 0.02, 2.05, 0.90, 0.24, rng, "bottle", 2)
        st.model("BarberShopChair_01", (x, 1.45, 0.12), 0.25, tall=1.3)
    s.room()
    shelf(-0.95, -0.35, 0.42, 0.66, 0.62, WHITE, 0.03, "gloss")
    shelf(-0.95, -0.35, 0.42, 0.66, 1.00, WHITE, 0.03, "gloss")
    for x in (-0.95, -0.35):
        st.box(x - 0.012, x + 0.012, 0.42, 0.66, 0.12, 1.0, st.mat("gloss", WHITE), 0.002)
    goods_shelf(-0.92, -0.38, 0.46, 0.62, 0.30, rng, "bottle", 4)
    goods_shelf(-0.92, -0.38, 0.46, 1.00, 0.28, rng, "bottle", 4)
    st.model("potted_plant_02", (0.72, 0.62, 0.12), tall=0.85)
    s.window()
    s.panel(0, 0.7, 3.1, 2.2, 0.3, 90, (1, 0.96, 0.9))
    s.panel(0, 1.6, 3.1, 2.2, 0.3, 100, (1, 0.96, 0.9))


WHEELS = 0.78, (1.29, -1.24), 0.32                         # m: half the track, the axles, the radius


def car(name, loc, turn):
    import os
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(st.CARS, name + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    r = bpy.data.objects.new("car", None)
    bpy.context.scene.collection.objects.link(r)
    for o in new:
        if o.parent is None:
            o.parent = r
    w = next(o for o in new if o.name.startswith("wheel"))
    for x in (-WHEELS[0], WHEELS[0]):
        for y in WHEELS[1]:
            q = st.again(w, (x, y, WHEELS[2]), (0, 0, math.pi if x > 0 else 0), 1.0)
            q.parent = r
    w.parent = None
    bpy.data.objects.remove(w)
    for o in new:
        if o != w and o.name.startswith("caliper"):
            bpy.data.objects.remove(o)
            break
    r.location, r.rotation_euler = loc, (0, 0, turn)
    return new


@scene(1.5, 4.6)
def auto(s, rng):
    s.walls((226, 228, 230), (176, 178, 180), side=(216, 218, 220))
    st.box(-1.5, 1.5, 4.5, 4.6, 1.9, 2.5, st.mat("gloss", (150, 28, 34)), 0.01)
    frame_on_wall(s, scenery(rng, 420, 220, "hills"), 0.0, 1.35, 1.7, 0.85, 4.5)
    s.room()
    car("sportiva", (0.0, 2.35, 0.12), 0.30 + math.pi)
    s.window()
    for y in (0.8, 1.8, 2.8):
        s.panel(0, y, 3.15, 2.6, 0.22, 110, (0.97, 0.98, 1.0))
        st.box(-1.2, 1.2, y - 0.06, y + 0.06, 3.14, 3.17, st.mat("glow", (246, 250, 255), scale=8.0), 0.002)


@scene(0.8, 2.6)
def ufficio(s, rng):
    s.walls((228, 228, 224), (140, 140, 142), side=(222, 222, 218))
    frame_on_wall(s, scenery(rng, 360, 220, "hills"), -0.3, 1.75, 1.15, 0.7)
    st.model("steel_frame_shelves_03", (0.95, 2.35, 0.12), tall=1.9)
    st.box(-1.15, 0.45, 1.55, 2.15, 0.80, 0.84, st.mat("wood", OAK), 0.004)
    for x in (-1.1, 0.40):
        st.box(x - 0.02, x + 0.02, 1.58, 2.12, 0.12, 0.80, st.mat("metal", (120, 120, 122)), 0.003)
    st.box(-0.66, -0.10, 1.88, 1.91, 0.96, 1.30, st.mat("gloss", BLACK), 0.006)
    st.box(-0.42, -0.34, 1.86, 1.96, 0.84, 0.97, st.mat("metal", (150, 150, 152)), 0.004)
    st.model("mid_century_lounge_chair", (-0.5, 1.25, 0.12), 0.5, tall=1.02)
    s.room()
    st.model("pachira_aquatica_01", (0.86, 0.62, 0.34), tall=1.45, part="_c")
    st.lathe([(0.001, 0), (0.15, 0), (0.18, 0.30), (0.17, 0.30), (0.145, 0.02)], st.mat("ceramic", (236, 234, 230)), (0.86, 0.62, 0.12), 48)
    st.lathe([(0.001, 0.27), (0.17, 0.27)], st.mat("leaf", (50, 40, 30)), (0.86, 0.62, 0.12), 32)
    for i in range(16):                                                                   # blinds, drawn up by half
        pass
    st.box(-1.5, 1.5, 0.10, 0.13, 2.72, 3.1, st.mat("plain", (214, 212, 206)), 0.002)
    s.window()
    s.panel(0, 0.9, 3.1, 1.6, 0.3, 90, (1, 0.97, 0.92))
    s.panel(0, 1.9, 3.1, 1.6, 0.3, 100, (1, 0.97, 0.92))


@scene(0.3, 2.2)
def agenzia(s, rng):
    s.walls((222, 226, 230), (150, 130, 108), side=(214, 218, 222))
    frame_on_wall(s, scenery(rng, 360, 220), 0.45, 1.8, 1.2, 0.75)
    st.box(-0.9, 0.9, 1.45, 1.95, 0.80, 0.84, st.mat("gloss", WHITE), 0.004)
    st.box(-0.86, 0.86, 1.48, 1.50, 0.12, 0.80, st.mat("gloss", (40, 88, 124)), 0.004)
    st.model("potted_plant_02", (-1.1, 1.8, 0.12), tall=1.0)
    st.model("modern_ceiling_lamp_01", (0.0, 1.5, 2.1), tall=1.0)
    s.room()
    for x in (-0.72, -0.24, 0.24, 0.72):                                                  # sheets lit from behind, on wires
        for q in (-0.17, 0.17):
            st.tube([(x + q, 0.3, 0.3), (x + q, 0.3, 3.1)], 0.0018, st.mat("metal", (190, 190, 190)), 6)
        for z in (0.95, 1.50, 2.05):
            if rng.random() < 0.10:
                continue
            kind = ("house", "hills", None)[int(rng.integers(3))]
            st.box(x - 0.19, x + 0.19, 0.296, 0.308, z - 0.25, z + 0.25, st.mat("gloss", (250, 250, 250)), 0.003)
            m = st.picture(advert(rng, kind=kind), 0.3)
            t = m.node_tree
            b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
            im = next(n for n in t.nodes if n.type == "TEX_IMAGE")
            t.links.new(im.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = 0.55
            st.plane(x - 0.165, x + 0.165, z - 0.235, z + 0.235, 0.294, m)
    s.window()
    s.panel(0, 1.1, 3.1, 2.0, 0.3, 90, (1, 0.95, 0.88))
    for x in (-0.5, 0.5):
        s.spot(x, 1.2, x, 2.1, 1.6, 70)


@scene(0.9, 3.0)
def vuoto(s, rng):
    s.walls((206, 202, 194), (128, 124, 118), side=(198, 194, 186))
    st.box(0.40, 1.20, 2.95, 3.0, 0.12, 2.2, st.mat("plain", (222, 220, 214)), 0.004)
    st.box(-1.3, -0.5, 2.96, 3.0, 1.0, 1.9, st.mat("plaster", (184, 176, 164)), 0.0)
    s.room()
    w, al = st.mat("metal", (190, 192, 194)), 0.24
    for q in (-1, 1):                                                                    # a ladder
        st.tube([(-0.62 + q * 0.22, 0.75, 0.12), (-0.62 + q * 0.16, 1.05, 1.85)], 0.016, w, 8)
        st.tube([(-0.62 + q * 0.22, 1.45, 0.12), (-0.62 + q * 0.16, 1.07, 1.85)], 0.013, w, 8)
    for i in range(6):
        t = (i + 1) / 7
        st.box(-0.84 + 0.05 * t, -0.40 - 0.05 * t, 0.71 + 0.30 * t, 0.79 + 0.30 * t, 0.12 + 1.73 * t - 0.012, 0.12 + 1.73 * t + 0.012, w, 0.003)
    for x, y, z, k, a in ((0.52, 0.9, 0.12, 0.5, 0.2), (0.60, 0.95, 0.44, 0.42, -0.3), (0.12, 1.15, 0.12, 0.45, 0.6)):
        st.model("cardboard_box_01", (x, y, z), a, wide=k)
    for i, c in enumerate(((240, 240, 236), (240, 240, 236), (200, 60, 50))):
        st.lathe([(0.001, 0), (0.09, 0), (0.09, 0.19), (0.085, 0.20), (0.001, 0.195)], st.mat("plain", c), (-0.05 + 0.2 * i - 0.1 * (i == 2), 0.62 + 0.1 * (i % 2), 0.12), 32)
    s.window()
    pendant(s, 0.1, 1.5, 2.2, 0.06, WHITE, 90, "globe")


@scene(0.06, 2.4)
def affittasi(s, rng):
    from PIL import Image, ImageDraw, ImageFont
    s.walls((190, 186, 178), (120, 116, 110))
    s.room()
    r = np.random.default_rng(5)
    for i, x in enumerate(np.arange(-1.5, 1.5, 0.62)):                                  # sheets of packing paper on the glass, with gaps
        V, F, n, k = [], [], 24, 40
        x0, x1, z0, z1 = x + 0.012, x + 0.66 - 0.02, 0.10 + r.uniform(0, 0.05), 2.55 + r.uniform(-0.05, 0.12)
        for a in range(k):
            for b in range(n):
                u, v = b / (n - 1), a / (k - 1)
                V.append((x0 + (x1 - x0) * u, 0.05 + 0.006 * math.sin(u * 9 + v * 4 + i) * math.sin(v * 13 + i) + 0.003 * math.sin(u * 31 + v * 17) + 0.02 * (u > 0.97) * v, z0 + (z1 - z0) * v))
        F = [(a * n + b, a * n + b + 1, (a + 1) * n + b + 1, (a + 1) * n + b) for a in range(k - 1) for b in range(n - 1)]
        m = st.mat("paper", (206, 180, 140) if i % 2 else (214, 190, 152))
        st.add("sheet", V, F, m)
    im = Image.new("RGB", (420, 300), (250, 248, 240))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 420, 96], fill=(186, 38, 36))
    try:
        f = ImageFont.truetype("DejaVuSans-Bold.ttf", 56)
        d.text((210, 48), "AFFITTASI", font=f, fill=(255, 255, 255), anchor="mm")
        d.text((210, 150), "120 m²", font=f, fill=(40, 40, 44), anchor="mm")
    except OSError:
        pass
    for i in range(3):
        d.rectangle([80, 210 + 24 * i, 340 - 40 * i, 220 + 24 * i], fill=(110, 110, 112))
    st.plane(-0.30, 0.30, 1.35, 1.78, 0.030, st.picture(im, 0.4))
    s.window()
    pendant(s, 0.3, 1.4, 2.4, 0.06, WHITE, 120, "globe")
    s.exposure = 0.4


@scene(0.55, 1.6)
def casalinghi(s, rng):
    s.walls((206, 216, 218), (170, 140, 104))
    V = ("ceramic_vase_01", "ceramic_vase_02", "ceramic_vase_04", "jug_01", "brass_vase_03", "antique_ceramic_vase_01", "pot_enamel_01", "metal_jug", "brass_pot_01", "vintage_electric_kettle")
    for z in (1.0, 1.42, 1.84, 2.26):
        shelf(-1.0, 1.0, 1.28, 1.6, z, OAK)
        for i in range(6):
            n = V[int(rng.integers(len(V)))]
            if rng.random() < 0.22:
                for k in range(6):
                    st.lathe([(0.001, 0.004), (0.06, 0.004), (0.10, 0.016), (0.102, 0.018), (0.06, 0.009), (0.001, 0.009)], st.mat("ceramic", ((240, 240, 236), (92, 130, 150), (214, 150, 110))[i % 3]), (-0.83 + 0.333 * i, 1.44, z + 0.014 * k), 36)
            else:
                st.model(n, (-0.83 + 0.333 * i, 1.44, z), rng.uniform(-0.6, 0.6), tall=rng.uniform(0.2, 0.3))
    s.room()
    st.box(-0.92, 0.92, 0.38, 0.94, 0.745, 0.785, st.mat("wood", OAK), 0.006)
    for x in (-0.84, 0.84):
        for y in (0.44, 0.88):
            st.box(x - 0.028, x + 0.028, y - 0.028, y + 0.028, 0.12, 0.745, st.mat("wood", OAK), 0.004)
    st.model("tea_set_01", (0.05, 0.6, 0.785), 0.4, tall=0.17, part="teapot")
    for x in (-0.55, 0.5):
        for k, (r, c) in enumerate(((0.145, (232, 230, 224)), (0.115, (70, 112, 134)))):
            st.lathe([(0.001, 0.004), (r * 0.66, 0.005), (r, 0.018), (r * 1.01, 0.020), (r * 0.66, 0.011), (0.001, 0.010)], st.mat("ceramic", c), (x, 0.55, 0.785 + 0.011 * k), 48)
        st.lathe([(0.001, 0.02), (0.03, 0.02), (0.06, 0.07), (0.057, 0.07), (0.028, 0.028), (0.001, 0.027)], st.mat("ceramic", (226, 150, 104)), (x, 0.55, 0.80), 36)
        st.lathe([(0.001, 0), (0.030, 0.001), (0.004, 0.010), (0.004, 0.09), (0.036, 0.14), (0.032, 0.20), (0.031, 0.20), (0.034, 0.14), (0.001, 0.095)], st.mat("glass", (250, 250, 250)), (x + 0.2, 0.66, 0.785), 28)
    st.model("ceramic_vase_02", (-0.16, 0.8, 0.785), tall=0.3)
    st.model("wicker_basket_02", (-0.66, 0.34, 0.12), tall=0.36)
    st.model("metal_jug", (0.66, 0.34, 0.12), tall=0.36)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.6, 0.8, 95, (1, 0.88, 0.72))
        s.spot(x, 0.8, x, 1.45, 1.6, 80, (1, 0.88, 0.72))


@scene(0.55, 1.8)
def macelleria(s, rng):
    s.walls((238, 240, 240), (190, 176, 168), side=(232, 236, 236))
    m = st.mat("gloss", (216, 224, 226))
    for i in range(18):                                                                 # tiles
        st.box(-1.45 + 0.163 * i, -1.45 + 0.163 * i + 0.158, 1.79, 1.80, 0.9, 2.5, m, 0.001)
    st.tube([(-1.3, 1.5, 2.25), (1.3, 1.5, 2.25)], 0.014, st.mat("metal", (190, 190, 190)))
    for i in range(8):
        x = -1.0 + 0.285 * i
        st.tube([(x, 1.5, 2.25), (x, 1.5, 2.12)], 0.003, st.mat("metal", (190, 190, 190)), 6)
        if i % 2:
            st.lathe([(0.001, 0.0), (0.035, 0.02), (0.10, 0.14), (0.115, 0.26), (0.08, 0.42), (0.03, 0.52), (0.001, 0.56)], st.mat("bread", (168, 84, 60), (110, 48, 36)), (x, 1.5, 1.56))
        else:
            for q in (-0.05, 0.02, 0.08):
                st.tube([(x + q, 1.5, 2.12), (x + q, 1.5, 1.66)], 0.024, st.mat("bread", (150, 50, 42), (90, 30, 26)), 14)
    s.room()
    st.box(-1.0, 1.0, 0.35, 0.95, 0.12, 0.72, st.mat("gloss", (244, 246, 246)), 0.01)
    st.box(-0.97, 0.97, 0.37, 0.93, 0.72, 0.735, st.mat("metal", (206, 210, 212)), 0.002)
    for i in range(7):
        x = -0.84 + 0.28 * i
        st.box(x - 0.125, x + 0.125, 0.42, 0.86, 0.735, 0.752, st.mat("ceramic", WHITE), 0.006)
        red = st.mat("leather", ((158, 36, 38), (186, 74, 68), (206, 130, 116), (128, 26, 30))[i % 4], scale=3)
        for k in range(5 if i % 3 else 3):
            if i % 3 == 0:
                st.turned(st.loaf(red, 0.20, 0.045, 0, i), (x, 0.50 + 0.13 * k, 0.752), 0.05)
            elif i % 3 == 1:
                st.turned(st.loaf(red, 0.21, 0.02, 0, k), (x + rng.uniform(-0.01, 0.01), 0.47 + 0.075 * k, 0.752), rng.uniform(-0.1, 0.1))
            else:
                f = st.lathe([(0.001, 0), (0.05, 0.002), (0.054, 0.012), (0.05, 0.022), (0.001, 0.024)], red, (x + 0.05 * (-1) ** k, 0.47 + 0.075 * k, 0.752), 28)
        for g in range(3):
            st.turned(st.leaves(9, rng, 0.05, 0.05, st.mat("leaf", (64, 110, 44)), 0.06, 0.03), (x + 0.14, 0.45 + 0.17 * g, 0.735))
    for q in (-1.0, 1.0):
        st.box(q - 0.006, q + 0.006, 0.35, 0.95, 0.72, 1.05, st.mat("glass", (240, 250, 250)), 0.001)
    s.window()
    s.panel(0, 0.55, 3.1, 2.2, 0.2, 90, (1, 0.94, 0.92))
    s.panel(0, 1.4, 3.1, 2.2, 0.2, 80, (1, 0.97, 0.95))


@scene(0.55, 1.7)
def ferramenta(s, rng):
    s.walls((196, 196, 190), (150, 146, 140))
    st.box(-1.1, 1.1, 1.62, 1.70, 0.9, 2.5, st.mat("plain", (120, 130, 136)), 0.004)
    for i in range(7):
        st.model(("wooden_hammer_01", "Drill_01", "brass_pan_01", "magnifying_glass_01")[i % 4] if i % 4 < 2 else "wooden_hammer_01", (-0.9 + 0.3 * i, 1.58, 1.95 + 0.06 * (i % 2)), tall=0.28)
        st.model("garden_gloves_01" if i % 2 else "Drill_01", (-0.9 + 0.3 * i, 1.58, 1.52), wide=0.20, tilt=(math.pi / 2 if i % 2 else 0, 0))
    goods_shelf(-1.05, 1.05, 1.45, 1.05, 0.26, rng, "tin", 4)
    shelf(-1.1, 1.1, 1.4, 1.7, 1.05, (220, 220, 216), 0.025, "plain")
    s.room()
    st.box(-0.95, 0.95, 0.42, 0.95, 0.12, 0.48, st.mat("wood", OAK), 0.005)
    st.model("metal_tool_chest", (-0.60, 0.68, 0.48), 0.15, wide=0.58)
    st.model("watering_can_metal_01", (0.02, 0.66, 0.48), 1.2, tall=0.34)
    st.model("garden_gnome", (0.42, 0.66, 0.48), -0.2, tall=0.50)
    st.model("Drill_01", (-0.05, 0.50, 0.48), 0.3, tall=0.22)
    st.model("spray_paint_bottles", (0.78, 0.62, 0.48), tall=0.24, part="bottles")
    st.model("potted_plant_04", (0.74, 0.82, 0.48), tall=0.36)
    for i, x in enumerate((-0.7, -0.35, 0.05, 0.45)):
        st.model("planter_pot_clay", (x, 0.27, 0.12), tall=0.16 + 0.03 * (i % 2))
    st.model("old_tyre", (0.85, 0.30, 0.12), tall=0.5)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.6, 0.6, 100, (1, 0.92, 0.8))
        s.spot(x, 0.8, x, 1.6, 1.6, 85, (1, 0.92, 0.8))


@scene(0.55, 1.6)
def giocattoli(s, rng):
    s.walls((246, 226, 170), (186, 150, 108), side=(236, 214, 158))
    pal = ((206, 60, 54), (52, 120, 180), (244, 186, 50), (90, 160, 90), (226, 120, 60))
    for z in (1.05, 1.50, 1.95):
        shelf(-1.0, 1.0, 1.28, 1.6, z, WHITE, 0.025, "gloss")
        for i in range(6):
            x = -0.83 + 0.333 * i
            k = int(rng.integers(5))
            if k == 0:
                st.model("rubber_duck_toy", (x, 1.44, z), rng.uniform(-0.6, 0.6), tall=0.24)
            elif k == 1:
                st.model("carved_wooden_elephant", (x, 1.44, z), rng.uniform(-0.8, 0.8) + 1.57, tall=0.20)
            elif k == 2:
                for q, (a, b) in enumerate(((-0.05, 0), (0.05, 0), (0, 1))):
                    st.box(x + a - 0.045, x + a + 0.045, 1.38, 1.47, z + 0.092 * b, z + 0.092 * b + 0.09, st.mat("gloss", pal[int(rng.integers(5))]), 0.008)
            elif k == 3:
                st.lathe([(0.001, 0), (0.05, 0.012), (0.09, 0.05), (0.105, 0.105), (0.09, 0.16), (0.05, 0.198), (0.001, 0.21)], st.mat("gloss", pal[int(rng.integers(5))]), (x, 1.44, z), 40)
            else:
                goods_shelf(x - 0.14, x + 0.14, 1.36, z, 0.3, rng, "box", 1)
    s.room()
    st.box(-0.95, 0.95, 0.38, 0.88, 0.12, 0.40, st.mat("gloss", (70, 140, 190)), 0.01)
    f = st.Field((-0.24, -0.22, -0.01), (0.24, 0.20, 0.66), 0.010)                                                # a teddy bear
    f.ball((0, 0.0, 0.20), (0.14, 0.12, 0.17), 0.03)
    f.ball((0, -0.01, 0.44), (0.12, 0.11, 0.11), 0.03)
    f.ball((0, -0.105, 0.415), (0.05, 0.045, 0.04), 0.02)
    for q in (-1, 1):
        f.ball((q * 0.095, 0.01, 0.535), (0.042, 0.025, 0.042), 0.015)
        f.rod((q * 0.11, -0.01, 0.30), (q * 0.17, -0.09, 0.17), 0.048, 0.050, 0.03)
        f.rod((q * 0.08, -0.03, 0.08), (q * 0.13, -0.16, 0.06), 0.060, 0.062, 0.03)
    V, F = f.surface()
    V += np.random.default_rng(1).normal(0, 0.0025, V.shape)
    fur = st.mat("knit", (166, 110, 62), scale=0.35)
    parts = [st.add("bear", V, F, fur)]
    for q in (-1, 1):
        parts.append(st.lathe([(0.001, 0.012), (0.009, 0.007), (0.011, 0)], st.mat("gloss", (20, 16, 14)), (q * 0.045, -0.108, 0.47), 16, (math.pi / 2, 0, 0)))
    parts.append(st.lathe([(0.001, 0.01), (0.014, 0.006), (0.016, 0)], st.mat("gloss", (30, 20, 18)), (0, -0.146, 0.43), 16, (math.pi / 2, 0, 0)))
    b = st.join(parts)
    st.turned(b, (-0.48, 0.66, 0.40), 0.2, 1.05)
    st.model("rubber_duck_toy", (0.0, 0.6, 0.40), 0.4, tall=0.34)
    st.model("chess_set", (0.52, 0.62, 0.40), 0.3, wide=0.5)
    st.model("football", (-0.05, 0.27, 0.12), part="inflated", tall=0.22)
    st.model("Ukulele_01", (0.86, 0.72, 0.40), -0.2, tall=0.6)
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.6, 0.6, 95, (1, 0.92, 0.8))
        s.spot(x, 0.8, x, 1.5, 1.5, 75, (1, 0.92, 0.8))


@scene(0.5, 1.5)
def elettronica(s, rng):
    s.walls((40, 44, 52), (110, 112, 116), side=(36, 40, 48))
    for x, z, w in ((-0.58, 1.78, 0.98), (0.58, 1.78, 0.98), (-0.58, 1.10, 0.98), (0.58, 1.10, 0.98)):                          # screens that show pictures
        h = w * 0.56
        st.box(x - w / 2 - 0.012, x + w / 2 + 0.012, 1.44, 1.48, z - h / 2 - 0.012, z + h / 2 + 0.012, st.mat("gloss", BLACK), 0.004)
        m = st.picture(scenery(rng, 400, 224), 0.2)
        t = m.node_tree
        b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
        im = next(n for n in t.nodes if n.type == "TEX_IMAGE")
        t.links.new(im.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1.6
        st.plane(x - w / 2, x + w / 2, z - h / 2, z + h / 2, 1.438, m)
    s.room()
    st.box(-0.95, 0.95, 0.36, 0.84, 0.12, 0.64, st.mat("gloss", (238, 238, 236)), 0.008)
    for i, x in enumerate((-0.72, -0.24, 0.26)):                                          # thin computers, open
        st.box(x - 0.16, x + 0.16, 0.48, 0.70, 0.64, 0.652, st.mat("metal", (190, 192, 196)), 0.003)
        q = st.box(-0.16, 0.16, -0.004, 0.004, 0, 0.21, st.mat("metal", (190, 192, 196)), 0.002)
        q.location, q.rotation_euler = (x, 0.735, 0.752), (-0.28, 0, 0)
        p = st.plane(-0.152, 0.152, -0.096, 0.096, 0, st.picture(scenery(rng, 300, 190), 0.2))
        p.location, p.rotation_euler = (x, 0.729, 0.752), (-0.28, 0, 0)
    st.model("vintage_video_camera", (0.56, 0.60, 0.64), 0.6, tall=0.22)
    st.model("gaming_console", (0.80, 0.60, 0.64), -0.3, wide=0.24)
    for i in range(6):
        st.box(-0.86 + 0.11 * i, -0.86 + 0.11 * i + 0.07, 0.40, 0.408, 0.64, 0.79, st.mat("gloss", ((30, 30, 34), (210, 210, 214), (60, 90, 140))[i % 3]), 0.006, (-0.3, 0, 0))
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.58, 0.7, 75, (0.94, 0.97, 1.0))
    s.panel(0, 1.0, 3.1, 2.0, 0.2, 30, (0.9, 0.95, 1.0))


@scene(0.5, 1.6)
def edicola(s, rng):
    s.walls((214, 212, 204), (140, 134, 126))
    for j, z in enumerate((0.85, 1.15, 1.45, 1.75, 2.05, 2.35)):
        st.box(-1.05, 1.05, 1.34, 1.37, z - 0.02, z + 0.03, st.mat("wood", OAK), 0.002)
        for i in range(11):
            q = st.cover(rng, 0.185, 0.27, 0.22, int(rng.integers(4)))
            q.location = (-0.95 + 0.19 * i, 1.40, z)
    s.room()
    st.box(-0.95, 0.95, 0.34, 0.80, 0.12, 0.52, st.mat("wood", WALNUT), 0.005)
    from PIL import Image, ImageDraw
    for i in range(6):                                                                   # piles of newspapers
        im = Image.new("RGB", (200, 280), (236, 233, 224))
        d = ImageDraw.Draw(im)
        d.rectangle([12, 10, 188, 40], fill=((30, 30, 34), (150, 30, 34), (30, 60, 110))[i % 3])
        im.paste(scenery(rng, 112, 90), (12, 78))
        d.rectangle([12, 48, 188, 60], fill=(70, 70, 72))
        for c in range(3):
            for k in range(22):
                y = 176 + 4 * k if c < 2 else 78 + 8 * k
                d.line([12 + 60 * c, y, 12 + 60 * c + int(rng.integers(40, 54)), y], fill=(130, 130, 130))
        x = -0.78 + 0.31 * i
        h = rng.uniform(0.05, 0.14)
        st.box(x - 0.14, x + 0.14, 0.38, 0.76, 0.52, 0.52 + h, st.mat("paper", (232, 229, 220)), 0.004)
        p = st.plane(-0.14, 0.14, -0.19, 0.19, 0, st.picture(im, 0.7))
        p.location, p.rotation_euler = (x, 0.57, 0.521 + h), (-math.pi / 2, 0, 0)
    for x in (-0.8, 0.82):                                                                 # a stand with postcards
        st.tube([(x, 0.5, 0.12), (x, 0.5, 2.1)], 0.012, st.mat("metal", (180, 180, 180)))
        for z in np.arange(1.0, 2.0, 0.19):
            for q in (-0.09, 0.09):
                st.plane(x + q - 0.075, x + q + 0.075, z, z + 0.11, 0.44, st.picture(scenery(rng, 150, 105), 0.3))
    s.window()
    for x in (-0.8, -0.25, 0.3, 0.8):
        s.spot(x, 0.1, x * 0.85, 0.56, 0.6, 90, (1, 0.94, 0.86))
        s.spot(x, 0.7, x, 1.45, 1.6, 85, (1, 0.94, 0.86))


if __name__ == "__main__":
    a = sys.argv[1:]
    get = lambda k, d: a[a.index(k) + 1] if k in a else d
    out = a[0]
    st.MODELS, st.CARS = get("--models", "models"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../godot/game/car/models")
    os.makedirs(out, exist_ok=True)
    for n in get("--only", ",".join(SCENES)).split(","):
        render(n, out, int(get("--samples", 96)), 0.5 if "--preview" in a else 1.0)
