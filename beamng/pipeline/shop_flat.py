"""A shop window as a flat picture, from the same renders (beamng/blender/shop_scenes.py) that the Godot game shows with depth.

BeamNG has no shader that looks into a room, so its windows get the view of somebody who stands 4 m in front of them, with the frame, the
bars and a little of the sky in the glass. shop_pictures.py puts these pictures into the atlases of a level; godot/export/shopwins.py asks
here how such a cell looks, to know it again. Needs only numpy and PIL: no level, no config."""
import functools, hashlib, os, re, sys
import numpy as np
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.join(REPO, "godot", "export"))
TEXTURES = os.path.join(REPO, "godot", "game", "textures")
ACROSS = 6                              # as tools/make_shop_textures.py lays them
WIDE, TALL = 3.0, 3.25                  # m: what a render shows at the glass
HIGH, LOW = 2.6, 2.1                    # m: how high a window is taken to be, and at least, before it becomes two
NAMED = {"abiti": "abiti_donna", "cappotti": "abiti_uomo"}
FRAMES = ((40, 40, 42), (72, 80, 92), (86, 66, 48), (150, 152, 154))


def dice(*what):
    return int(hashlib.sha1("/".join(map(str, what)).encode()).hexdigest()[:8], 16) / 2 ** 32


def plain(material):
    return re.sub(r"__[0-9a-f]{8}$", "", material)


def place(material):
    """The name all materials of one atlas have in common: mp_manno_cut__1a2b3c4d, mp_manno_atlas -> mp_manno"""
    return re.sub(r"_(atlas|cut|cutout|cloth2?|ferro|tinta|lit|vetro|letters|schermo)$", "", plain(material))


@functools.lru_cache(1)
def _sheets():
    return Image.open(os.path.join(TEXTURES, "shop_room.jpg")).convert("RGB"), Image.open(os.path.join(TEXTURES, "shop_front.webp")).convert("RGBA")


@functools.lru_cache(64)
def scene(name):
    """The render of a scene, the things in the window before the room."""
    import shopwins
    i = shopwins.SCENES.index(name)
    room, front = _sheets()
    w, h = room.size[0] // ACROSS, room.size[1] // -(-len(shopwins.SCENES) // ACROSS)
    box = (i % ACROSS * w, i // ACROSS * h, (i % ACROSS + 1) * w, (i // ACROSS + 1) * h)
    im = room.crop(box).convert("RGBA")
    im.alpha_composite(front.crop(box))
    return im.convert("RGB")


def scenes(kind, where, n, taken=()):
    """n scenes for a window of this kind: neighbours differ, and so do the windows of an atlas as long as there are others."""
    import shopwins
    pool = list(shopwins.ANY if kind == "any" else shopwins.KINDS.get(kind, (kind,)))
    order = sorted(pool, key=lambda s: (s in taken, s != kind, dice(where, s)))
    return [order[i % len(order)] for i in range(n)]


def pane(name, w, h, high, flip):
    """(as seen by day, its light at night) of one pane, arrays 0..1 (sRGB)"""
    im = scene(name)
    k = im.size[0] / WIDE
    half, foot = high * w / h / 2 * k, im.size[1]
    im = im.crop((round(im.size[0] / 2 - half), round(foot - high * im.size[1] / TALL), round(im.size[0] / 2 + half), foot)).resize((w, h), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    if flip:
        a = a[:, ::-1]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    up, along = 1 - y / h, (x + 0.45 * y) / h
    sky = 0.03 + 0.10 * up ** 2 + 0.05 * (np.exp(-((along - 0.42) / 0.10) ** 2) + np.exp(-((along - 0.68) / 0.04) ** 2))
    return 0.97 * a ** 0.84 * (1 - sky[..., None]) + np.array((0.72, 0.79, 0.86), np.float32) * sky[..., None], a


def draw(kind, w, h, where, taken=()):
    """(picture by day, picture of its light, scenes) of a cell w x h px; kind as in shop_cells.json ("bar", "any+door")."""
    kind, _, door = kind.partition("+")
    high = min(HIGH, WIDE * h / w)
    n = 1 if high >= LOW else int(np.ceil(HIGH * w / h / WIDE))
    high = high if n == 1 else HIGH
    m = h / high                                                        # px a metre
    names = scenes(kind, where, n, taken)
    at = np.round(np.linspace(0, w, n + 1)).astype(int)
    import shopwins
    parts = [pane(s, b - a, h, min(high, WIDE * h / (b - a)), s not in shopwins.WRITTEN and dice(where, i, "flip") < 0.5) for i, (s, a, b) in enumerate(zip(names, at, at[1:]))]
    day, light = (np.concatenate([p[j] for p in parts], 1) for j in (0, 1))
    bar = np.zeros((h, w), bool)
    t = max(1, round(0.045 * m))
    bar[:t], bar[h - t:], bar[:, :t], bar[:, w - t:] = True, True, True, True
    thin = max(1, round(0.035 * m))
    for a, b in zip(at, at[1:]):
        bar[:, max(0, a - t):a + t] |= a > 0
        if (b - a) / m > 1.7:
            c = (a + b) // 2
            bar[:, c - thin // 2:c - thin // 2 + thin] = True
    if high > 2.3:
        y = h - round(2.12 * m)
        bar[y:y + thin] = True
    frame = np.array(FRAMES[int(dice(where, "frame") * len(FRAMES))], np.float32) / 255
    day[bar], light[bar] = frame, 0
    if door:
        x = round(w * 0.82) if dice(where, "hinge") < 0.5 else round(w * 0.18)
        y0, y1 = h - round(1.45 * m), h - round(0.85 * m)
        day[y0:y1, x:x + max(2, round(0.03 * m))] = (0.74, 0.74, 0.75)
    return *(Image.fromarray((np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8)) for v in (day, light)), names


def cells_of(cells, where):
    """{cell: (box, day, light)} for the cells of one atlas in shop_cells.json ({name: [x0, y0, x1, y1, kind, colours]}); "drop" has none."""
    import shopwins
    out, taken = {}, set()
    for name in sorted(cells):
        x0, y0, x1, y1, kind, _ = cells[name]
        if kind == "drop":
            continue
        own = NAMED.get(name.removeprefix("v_"), name.removeprefix("v_")) if name.startswith("v_") else ""
        if kind == "any" and own in shopwins.SCENES:                     # the cell's name says what is in it
            kind = own
        day, light, names = draw(kind, x1 - x0, y1 - y0, f"{where}/{name}", taken)
        taken |= set(names)
        out[name] = ((x0, y0, x1, y1), day, light)
    return out


def colours(im):
    """The nine mean colours by which a cell is known."""
    return np.asarray(im.convert("RGB").resize((3, 3), Image.BOX), float).ravel()
