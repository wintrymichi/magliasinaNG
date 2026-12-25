"""What stands in the road tunnels of the Ticino zones (tunnels.py, v3.8): up to v3.7 a tube was bare concrete with two
endless strips of light.

By the Swiss norms for tunnels (SIA 197/2, ASTRA 13010, signs of the SSV), simplified: white edge lines and a middle line
(broken between two lanes of one direction, solid between two directions); light panels on the walls over a dark base;
lamps one by one in two rows; reflectors and guide lights on the kerbs; cable trays; joints of the lining every JOINT m;
an SOS cabinet with its lit sign every SOS m and a green emergency exit every EXIT m; escape signs with the way to the
nearest ends; pairs of jet fans under the vault of the longer ones; lane signals; the edge beam and the posts of a
gallery's open side; at each portal the tunnel sign (4.07) with the length. A long tunnel has the same things at the same
places in every zone that builds a part of it: all of them are counted from its start.
"""
import math, os
import numpy as np

import bng
from config import LEVEL_NAME

LAMP, LAMP_LEN = 8.0, 1.3        # m between lamps, their length
JOINT = 12.0
SOS, EXIT, ESCAPE = 150.0, 300.0, 50.0
FAN, FAN_MIN = 140.0, 500.0      # m between the pairs of fans; tunnels shorter than this have none
SIGNAL = 300.0
REFLECT = 24.0
PAINT = 0.012                    # m of the paint over the asphalt
DASH, GAP = 4.0, 8.0
BASE = 0.35                      # m of dark base under the wall panels
DIR = "art/shapes/tunnels"
L = f"/levels/{LEVEL_NAME}"
CELL = {"sos": (0, 0), "exit": (1, 0), "left": (2, 0), "right": (3, 0), "go": (0, 1), "tunnel": (1, 1), "door": (2, 1),
        "phone": (3, 1)}         # cells of the picture sheet, 4 x 2
GREEN = (0, 122, 74, 255)


# ------------------------------------------------------------------ pictures
def _man(d, x, y, h, c, way=1):
    """The running figure of the escape signs, h high, its middle at x, y."""
    s = h / 100.0
    P = lambda *q: [(x + way * a * s, y + b * s) for a, b in q]
    d.ellipse([x + way * 14 * s - 9 * s, y - 50 * s, x + way * 14 * s + 9 * s, y - 32 * s], fill=c)
    d.line(P((8, -28), (-4, 6)), fill=c, width=max(int(15 * s), 1))
    d.line(P((8, -24), (28, -10), (40, -18)), fill=c, width=max(int(7 * s), 1))
    d.line(P((4, -24), (-18, -16), (-26, 2)), fill=c, width=max(int(7 * s), 1))
    d.line(P((-4, 6), (18, 18), (14, 46)), fill=c, width=max(int(9 * s), 1))
    d.line(P((-6, 6), (-14, 28), (-38, 32)), fill=c, width=max(int(9 * s), 1))


def sheet(n=256):
    from PIL import Image, ImageDraw
    import signs_ch
    im = Image.new("RGB", (4 * n, 2 * n), (40, 42, 44))
    d = ImageDraw.Draw(im)

    def at(k):
        c, r = CELL[k]
        return c * n, r * n

    def text(cx, cy, s, h, fill):
        f = signs_ch._font(h)
        b = d.textbbox((0, 0), s, font=f)
        d.text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2), s, font=f, fill=fill)
    white, green, m = (250, 250, 248), GREEN[:3], n / 2
    x, y = at("sos")
    d.rectangle([x, y, x + n, y + n], fill=(232, 96, 20))
    text(x + m, y + m, "SOS", n * 0.42, white)
    x, y = at("phone")
    d.rectangle([x, y, x + n, y + n], fill=(214, 88, 22))
    d.rectangle([x + n * .08, y + n * .06, x + n * .92, y + n * .94], outline=(120, 45, 10), width=4)
    d.rectangle([x + n * .2, y + n * .16, x + n * .8, y + n * .42], fill=(245, 240, 230))
    text(x + m, y + n * .29, "SOS", n * 0.2, (190, 40, 20))
    d.rectangle([x + n * .2, y + n * .52, x + n * .8, y + n * .84], fill=(178, 28, 24))
    d.rectangle([x + n * .72, y + n * .46, x + n * .76, y + n * .5], fill=(60, 60, 60))
    for k, way in (("exit", 1), ("left", -1), ("right", 1)):
        x, y = at(k)
        d.rectangle([x, y, x + n, y + n], fill=green)
        d.rectangle([x + 6, y + 6, x + n - 6, y + n - 6], outline=white, width=5)
        if k == "exit":
            d.rectangle([x + n * .56, y + n * .16, x + n * .86, y + n * .84], fill=white)
            _man(d, x + n * .4, y + n * .52, n * .62, white, 1)
        else:
            _man(d, x + m - way * n * .2, y + m, n * .56, white, way)
            ax = x + m + way * n * .24
            d.polygon([(ax + way * n * .16, y + m), (ax - way * n * .04, y + m - n * .16), (ax - way * n * .04, y + m + n * .16)],
                      fill=white)
    x, y = at("go")
    d.rectangle([x, y, x + n, y + n], fill=(8, 10, 9))
    g = (40, 235, 90)
    d.rectangle([x + n * .44, y + n * .14, x + n * .56, y + n * .6], fill=g)
    d.polygon([(x + m, y + n * .88), (x + n * .24, y + n * .54), (x + n * .76, y + n * .54)], fill=g)
    x, y = at("tunnel")                                     # 4.07
    d.rectangle([x, y, x + n, y + n], fill=(0, 82, 158))
    d.rectangle([x + 8, y + 8, x + n - 8, y + n - 8], outline=white, width=6)
    d.pieslice([x + n * .14, y + n * .16, x + n * .86, y + n * .88], 180, 360, fill=white)
    d.rectangle([x + n * .14, y + n * .52, x + n * .86, y + n * .84], fill=white)
    d.pieslice([x + n * .25, y + n * .27, x + n * .75, y + n * .77], 180, 360, fill=(16, 18, 22))
    d.rectangle([x + n * .25, y + n * .52, x + n * .75, y + n * .84], fill=(16, 18, 22))
    d.polygon([(x + n * .47, y + n * .5), (x + n * .53, y + n * .5), (x + n * .62, y + n * .84), (x + n * .38, y + n * .84)],
              fill=(120, 124, 130))
    x, y = at("door")
    d.rectangle([x, y, x + n, y + n], fill=(0, 104, 64))
    d.rectangle([x + 8, y + 6, x + n - 8, y + n], outline=(0, 66, 40), width=6)
    d.rectangle([x + n * .3, y + n * .12, x + n * .7, y + n * .34], fill=(190, 205, 205))
    d.rectangle([x + n * .12, y + n * .55, x + n * .88, y + n * .59], fill=(205, 208, 208))
    _man(d, x + m, y + n * .78, n * .28, white, 1)
    return im


def plate_name(tb):
    return tb.props.get("NAME") or ""


def boards(tubes):
    """{material name: (tunnel name, length text)} of the signs before the portals."""
    out = {}
    for tb in tubes:
        if tb.kind != "road" or tb.box or tb.low or tb.length < 80.0 or not any(tb.live):
            continue
        n = tb.length
        txt = "%d m" % (round(n / 10) * 10) if n < 1000 else "%.1f km" % (n / 1000)
        name = plate_name(tb)
        tb.board = "mp_tunnel_board_%s" % "".join(c if c.isascii() and c.isalnum() else "_" for c in (name + "_" + txt)).lower()
        out[tb.board] = (name, txt)
    return out


def board_picture(name, txt):
    from PIL import Image, ImageDraw
    import signs_ch
    w, h = 512, 256
    im = Image.new("RGB", (w, h), (0, 82, 158))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, w - 7, h - 7], outline=(250, 250, 248), width=5)
    im.paste(sheet().crop((256, 256, 512, 512)).resize((150, 150)), (24, (h - 150) // 2 if not name else 80))
    white = (250, 250, 248)

    def text(cx, cy, s, size, width):
        while size > 12:
            f = signs_ch._font(size)
            b = d.textbbox((0, 0), s, font=f)
            if b[2] - b[0] <= width:
                break
            size -= 3
        d.text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2), s, font=f, fill=white)
    if name:
        text(w / 2, 46, name, 44, w - 40)
    text(335, 155 if name else h / 2, txt, 76, 300)
    return im


def write(lv, tubes):
    """The pictures of the level's tunnels."""
    d = os.path.join(lv, *DIR.split("/"))
    os.makedirs(d, exist_ok=True)

    def save(im, name):
        p = os.path.join(d, name)
        im.save(p + ".part", "PNG")
        os.replace(p + ".part", p)
    save(sheet(), "tunnel_signs_b.color.png")
    for m, (name, txt) in boards(tubes).items():
        save(board_picture(name, txt), m[3:] + "_b.color.png")


def materials(tubes):
    pic = f"{L}/{DIR}/tunnel_signs_b.color.png"
    out = [bng.material("mp_tunnel_paint", base_color=[0.86, 0.86, 0.84, 1], roughness=0.6, ground_type="ASPHALT"),
           bng.material("mp_tunnel_base", base_color=[0.09, 0.09, 0.1, 1], roughness=0.8, ground_type="CONCRETE"),
           bng.material("mp_tunnel_metal", base_color=[0.42, 0.44, 0.46, 1], roughness=0.45, metallic=0.7, ground_type="METAL"),
           bng.material("mp_tunnel_fixture", base_color=[1.0, 0.93, 0.8, 1], roughness=0.4,
                        detail={"emissiveFactor": [1.0, 0.9, 0.72], "instanceEmissive": True}),
           bng.material("mp_tunnel_guide", base_color=[1.0, 0.95, 0.85, 1], roughness=0.4,
                        detail={"emissiveFactor": [0.9, 0.85, 0.7], "instanceEmissive": True}),
           bng.material("mp_tunnel_signs", pic, roughness=0.45, ground_type="METAL"),
           bng.material("mp_tunnel_signs_lit", pic, roughness=0.45, ground_type="METAL",
                        detail={"emissiveMap": pic, "emissiveFactor": [0.75, 0.75, 0.75]})]
    for m in boards(tubes):
        out.append(bng.material(m, f"{L}/{DIR}/{m[3:]}_b.color.png", roughness=0.4, ground_type="METAL"))
    return out


# ------------------------------------------------------------------ shapes
class Pen:
    """Draws in a tube's own place: s m along it, n across, z over the floor."""

    def __init__(self, tb, add):
        self.tb, self.add = tb, add
        self.s = tb.s

    def p(self, s, n, z):
        tb = self.tb
        i = int(np.clip(np.searchsorted(self.s, s, "right") - 1, 0, len(self.s) - 2))
        f = np.clip((s - self.s[i]) / max(self.s[i + 1] - self.s[i], 1e-9), 0, 1)
        return tb.frame(i, n, z) * (1 - f) + tb.frame(i + 1, n, z) * f

    def quad(self, mat, a, b, c, d, toward):
        T = np.array([[a, b, c], [a, c, d]], np.float64)
        nr = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        flip = ((np.asarray(toward) - T.mean(1)) * nr).sum(1) < 0
        T[flip] = T[flip][:, ::-1]
        self.add(mat, T)

    def box(self, mat, s0, s1, n0, n1, z0, z1):
        C = {(i, j, k): self.p((s0, s1)[i], (n0, n1)[j], (z0, z1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        mid = sum(C.values()) / 8
        for f in (((0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
                  ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)), ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)),
                  ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))):
            q = [C[k] for k in f]
            c = sum(q) / 4
            self.quad(mat, *q, c + (c - mid))

    def picture(self, mat, cell, corners, nrm):
        """A picture of the sheet (cell None: the whole texture) on the corners top left, top right, bottom right, bottom left
        as the driver sees them; nrm (3,) the way it faces."""
        tl, tr, br, bl = [np.asarray(q, np.float64) for q in corners]
        if cell is None:
            u0, v0, u1, v1 = 0.0, 0.0, 1.0, 1.0
        else:
            c, r = CELL[cell]
            u0, u1 = c / 4 + 0.002, (c + 1) / 4 - 0.002
            v0, v1 = 1 - (r + 1) / 2 + 0.004, 1 - r / 2 - 0.004
        V = np.array([tl, bl, br, tl, br, tr])
        uv = np.array([[u0, v1], [u0, v0], [u1, v0], [u0, v1], [u1, v0], [u1, v1]])
        g = np.cross(V[1] - V[0], V[2] - V[0])
        if g @ nrm < 0:
            V, uv = V[::-1], uv[::-1]
        self.tb.plates.append((mat, V, uv, np.repeat(np.asarray(nrm, np.float64)[None], 6, 0)))

    def on_wall(self, mat, cell, s, sg, z, w, h, off=0.03):
        """A picture flat on the wall of side sg, its middle z over the floor."""
        n = sg * (self.tb.hw - off)
        a, b = self.p(s - w / 2, n, 0), self.p(s + w / 2, n, 0)
        # the driver looking at the wall of side +1 (left of the line) has the line's forward on the right
        l, r = (a, b) if sg > 0 else (b, a)
        up = np.array([0, 0, 1.0])
        inward = self.p(s, 0, 0) - self.p(s, n, 0)
        inward /= max(np.linalg.norm(inward), 1e-9)
        self.picture(mat, cell, (l + up * (z + h / 2), r + up * (z + h / 2), r + up * (z - h / 2), l + up * (z - h / 2)), inward)

    def across(self, mat, cell, s, n, z, w, h, way):
        """A picture hung across the lane, facing the traffic that comes along the line (way 1) or against it (-1)."""
        c = self.p(s, n, z)
        d = self.p(s + 0.5, n, z) - self.p(s - 0.5, n, z)
        t = np.r_[d[:2], 0] / max(np.hypot(*d[:2]), 1e-9) * way
        right = np.array([t[1], -t[0], 0])                   # of the driver, who looks along t
        up = np.array([0, 0, 1.0])
        self.picture(mat, cell, (c - right * w / 2 + up * h / 2, c + right * w / 2 + up * h / 2,
                                 c + right * w / 2 - up * h / 2, c - right * w / 2 - up * h / 2), -t)


def places(s0, s1, step, first=None):
    first = step / 2 if first is None else first
    return np.arange(s0 + first, s1 - 1.0, step)


def furnish(tb, add, i0, i1):
    tb.plates = []
    pen = Pen(tb, add)
    s0, s1 = float(tb.s[i0]), float(tb.s[i1])
    c, hw = tb.cw / 2, tb.hw
    up_ = lambda T: _up(T)
    # the paint
    for sg in (1, -1):
        add("mp_tunnel_paint", up_(tb.sweep([(sg * (c - 0.30), PAINT), (sg * (c - 0.15), PAINT)], i0, i1, False)))
    lanes2 = tb.cw >= 6.0
    if lanes2 and not tb.one_way:
        add("mp_tunnel_paint", up_(tb.sweep([(0.075, PAINT), (-0.075, PAINT)], i0, i1, False)))
    elif lanes2:
        for s in places(s0, s1 - DASH, DASH + GAP, 2.0):
            pen.quad("mp_tunnel_paint", pen.p(s, 0.075, PAINT), pen.p(s, -0.075, PAINT), pen.p(s + DASH, -0.075, PAINT),
                     pen.p(s + DASH, 0.075, PAINT), pen.p(s, 0, 5.0))
    # the dark base of the walls, in front of the panels
    for a, b, side in _stretches(tb.open_side[i0:i1 + 1]):
        for sg in (1, -1):
            if side != sg:
                add("mp_tunnel_base", tb.orient(tb.sweep([(sg * (hw - 0.02), KERB_Z), (sg * (hw - 0.02), KERB_Z + BASE)],
                                                         i0 + a, i0 + b, False), 0, True))
            else:
                _open(tb, pen, add, i0 + a, i0 + b, sg)
    closed = lambda s, sg: tb.open_side[int(np.clip(np.searchsorted(tb.s, s, "right") - 1, 0, len(tb.s) - 1))] != sg
    if tb.box or tb.low:                                    # an underpass: paint and a few lamps
        for s in places(s0, s1, 10.0):
            for sg in (1, -1):
                pen.box("mp_tunnel_fixture", s - 0.6, s + 0.6, sg * (hw - 0.5) - 0.12, sg * (hw - 0.5) + 0.12,
                        tb.crown - 0.16, tb.crown - 0.04)
        return
    # the lamps in two rows, the cable tray beside them
    ang = math.radians(58)
    ln, lz = hw * math.cos(ang), tb.wall + (tb.crown - tb.wall) * math.sin(ang)
    for s in places(s0, s1, LAMP):
        for sg in (1, -1):
            if closed(s, sg):
                pen.box("mp_tunnel_metal", s - LAMP_LEN / 2 - 0.06, s + LAMP_LEN / 2 + 0.06, sg * ln - 0.2, sg * ln + 0.2,
                        lz - 0.12, lz + 0.1)
                pen.quad("mp_tunnel_fixture", *[pen.p(s + a * LAMP_LEN / 2, sg * ln + b * 0.15, lz - 0.13)
                                                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], pen.p(s, 0, 0))
    a2 = math.radians(30)
    tn, tz = hw * math.cos(a2) - 0.16, tb.wall + (tb.crown - tb.wall) * math.sin(a2)
    for a, b, side in _stretches(tb.open_side[i0:i1 + 1]):
        for sg in (1, -1):
            if side != sg:
                for o in (((sg * (tn + 0.18), tz - 0.05), (sg * (tn - 0.18), tz - 0.05)),
                          ((sg * (tn - 0.18), tz - 0.05), (sg * (tn - 0.18), tz + 0.07))):
                    add("mp_tunnel_metal", tb.orient(tb.sweep(o, i0 + a, i0 + b, False), 0, True))
    # joints of the lining: a dark band on the vault
    ring = tb.ring()[1:-1]
    for s in places(s0, s1, JOINT):
        if not (closed(s, 1) and closed(s, -1)):
            continue
        for (n0, z0), (n1, z1) in zip(ring[:-1], ring[1:]):
            k = 0.995
            q = [pen.p(s + d, n * k, tb.wall + (z - tb.wall) * k) for d, (n, z) in
                 ((-0.04, (n0, z0)), (0.04, (n0, z0)), (0.04, (n1, z1)), (-0.04, (n1, z1)))]
            pen.quad("mp_tunnel_base", *q, pen.p(s, 0, 2.0))
    # guide lights on the kerbs
    for s in places(s0, s1, REFLECT):
        for sg in (1, -1):
            n = sg * (c + 0.12)
            pen.box("mp_tunnel_guide", s - 0.07, s + 0.07, n - 0.05, n + 0.05, KERB_Z, KERB_Z + 0.07)
    if tb.length < 80.0 or getattr(tb, "way", False):       # nor in a footway's (tunnels.WAYS)
        return
    # escape signs, SOS cabinets, emergency exits
    for k, s in enumerate(places(s0, s1, ESCAPE)):
        for sg in (1, -1):
            if closed(s, sg):
                back = s - s0 < s1 - s                      # the nearer end lies behind (seen on the wall: left for side 1)
                pen.on_wall("mp_tunnel_signs_lit", "left" if back == (sg > 0) else "right", s, sg, 1.35, 0.7, 0.45)
    for s in places(s0, s1, SOS, SOS / 2):
        if closed(s, -1):
            pen.box("mp_tunnel_metal", s - 0.42, s + 0.42, -hw + 0.01, -hw + 0.26, KERB_Z, 1.95)
            pen.on_wall("mp_tunnel_signs", "phone", s, -1, 1.1, 0.8, 1.6, off=0.28)
            for way in (1, -1):                             # the lit sign standing out of the wall
                pen.across("mp_tunnel_signs_lit", "sos", s - way * 0.05, -hw + 0.45, 2.45, 0.5, 0.5, way)
    if tb.length > EXIT:
        for s in places(s0, s1, EXIT, EXIT / 2 + 20.0):
            sg = 1
            if closed(s, sg):
                pen.box("mp_tunnel_base", s - 0.85, s + 0.85, hw - 0.06, hw + 0.02, KERB_Z, KERB_Z + 2.35)
                pen.on_wall("mp_tunnel_signs", "door", s, sg, KERB_Z + 1.1, 1.4, 2.2, off=0.08)
                pen.on_wall("mp_tunnel_signs_lit", "exit", s, sg, KERB_Z + 2.75, 0.9, 0.6, off=0.12 + 0.25)
    # lane signals and fans under the vault
    lanes = (tb.cw / 4, -tb.cw / 4) if lanes2 else (0.0,)
    if tb.length > SIGNAL:
        for s in places(s0, s1, SIGNAL, 60.0):
            for n in lanes:
                for way in (1, -1):
                    if tb.one_way and way < 0 or not tb.one_way and len(lanes) == 2 and (n > 0) == (way > 0):
                        continue                            # over the lane of its own traffic: right of the way it goes
                    pen.across("mp_tunnel_signs_lit", "go", s - way * 0.09, n, tb.crown - 0.85, 0.6, 0.6, way)
                pen.box("mp_tunnel_base", s - 0.08, s + 0.08, n - 0.36, n + 0.36, tb.crown - 1.2, tb.crown - 0.5)
    if tb.length > FAN_MIN and tb.crown > 5.0:
        for s in places(s0, s1, FAN, 100.0):
            for n in ((0.85, -0.85) if tb.cw > 6 else (0.0,)):
                _fan(pen, s, n, tb.crown - 0.62)
    # the board beside each portal
    if getattr(tb, "board", None):
        m = len(tb.s)
        for e, live in enumerate(tb.live):
            if live:
                way = 1 if e == 0 else -1
                s = tb.s[0] if e == 0 else tb.s[m - 1]
                # on the headwall over the opening, facing out
                q = pen.p(s, 0.0, tb.crown + 1.15)
                t = np.r_[tb.T[0 if e == 0 else m - 1], 0] * way
                right, up = np.array([t[1], -t[0], 0]), np.array([0, 0, 1.0])
                q = q - t * 0.3
                w, h = 3.0, 1.5
                pen.picture(tb.board, None, (q - right * w / 2 + up * h / 2, q + right * w / 2 + up * h / 2,
                                             q + right * w / 2 - up * h / 2, q - right * w / 2 - up * h / 2), -t)


KERB_Z = 0.15


def _up(T):
    nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2]
    T = T.copy()
    T[nz < 0] = T[nz < 0][:, ::-1]
    return T


def _stretches(v):
    import tunnels
    return tunnels.stretches(v)


def _fan(pen, s, n, z, r=0.42, length=3.2, k=12):
    """A jet fan: a drum along the tunnel with dark ends, on two hangers."""
    a = np.linspace(0, 2 * math.pi, k + 1)
    ring = [(n + r * math.cos(t), z + r * math.sin(t)) for t in a]
    c = pen.p(s, n, z)
    for (n0, z0), (n1, z1) in zip(ring[:-1], ring[1:]):
        q = [pen.p(s - length / 2, n0, z0), pen.p(s + length / 2, n0, z0), pen.p(s + length / 2, n1, z1), pen.p(s - length / 2, n1, z1)]
        m = sum(q) / 4
        pen.quad("mp_tunnel_metal", *q, m + (m - c) * 2)
        for sg in (-1, 1):
            e = s + sg * (length / 2 - 0.15)
            T = np.array([[pen.p(e, n, z), pen.p(e, n0, z0), pen.p(e, n1, z1)]])
            nr = np.cross(T[0, 1] - T[0, 0], T[0, 2] - T[0, 0])
            if nr @ (pen.p(s + sg * length, n, z) - T[0, 0]) < 0:
                T = T[:, ::-1]
            pen.add("mp_tunnel_base", T)
    for d in (-1.0, 1.0):
        pen.box("mp_tunnel_metal", s + d - 0.04, s + d + 0.04, n - 0.04, n + 0.04, z + r - 0.05, z + r + 0.45)


def _open(tb, pen, add, a, b, sg):
    """The open side of a gallery: a parapet, the edge beam the vault rests on, posts."""
    import tunnels
    k = tunnels.shut(1)[0]
    ring = tb.ring()
    n_v, z_v = ring[1 + k]                                 # where the vault ends (side +1)
    ho = tb.hw_out
    A = lambda o, inside: tb.orient(tb.sweep(o, a, b, False), 0, inside)
    wall = "mp_tunnel_portal"
    # parapet 0.9 m, its top and outside down to the foot
    add(wall, A([(sg * tb.hw, 0.0), (sg * tb.hw, 0.9)], True))
    add(wall, _up(tb.sweep([(sg * tb.hw, 0.9), (sg * ho, 0.9)], a, b, False)))
    add(wall, A([(sg * ho, 0.9), (sg * ho, -0.6)], False))
    # the slab from the vault out to the beam and the beam, 0.7 m high
    zt = z_v + 0.55
    add(wall, A([(sg * n_v, z_v), (sg * ho, z_v)], True))
    add(wall, A([(sg * ho, z_v), (sg * ho, zt)], False))
    x = tb.extrados(np.array([n_v * ho / tb.hw]))[0]
    add(wall, _up(tb.sweep([(sg * ho, zt), (sg * n_v * ho / tb.hw, max(float(x), zt))], a, b, False)))
    for s in np.arange(tb.s[a] + 0.3, tb.s[b] - 0.1, tunnels.GAL_POST):
        n0, n1 = sorted((sg * (tb.hw + 0.02), sg * (ho - 0.02)))
        pen.box(wall, s - 0.25, s + 0.25, n0, n1, 0.9, z_v + 0.02)
