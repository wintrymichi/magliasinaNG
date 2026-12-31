"""The skin of a car as one distance field, from a few curves in the side, top and front view."""
import numpy as np

from carlib import Curve, smooth, smax, smin, unit

AXLE = 1.30            # the game's wheels: axles at z = -1.30 and 1.30, hubs 0.32 above the ground
HUB = 0.32
TRACK = 0.77


class Shape:
    """Fields to set: see the three cars. z runs from the nose (-) to the tail (+)."""
    plan = Curve((-2, .8), (2, .8))           # half width at the shoulder
    shoulder = Curve((-2, .7), (2, .8))       # height of the widest line
    section = Curve((-.6, .05), (0, 0), (.2, .05))        # how far the side draws back, by height over the shoulder
    deck = Curve((-2, .7), (2, .9))           # height of bonnet and boot lid on the middle line
    crown = Curve((-2, .05), (2, .05))        # how much lower it is at the side
    nose = Curve((.2, -2.0), (.8, -1.9))      # z of the front on the middle line, by height
    nose_bow = (.10, .16)                     # how far the front comes back at the side: x^2 and x^6 parts
    tail = Curve((.2, 2.0), (1, 1.9))
    tail_bow = (.05, .10)
    floor = Curve((-2, .2), (2, .22))
    edge = .10                                # radius between side and bonnet
    corner_f = .10
    corner_r = .08
    lip = .035                                # radius at the floor
    axles = (-AXLE, AXLE)
    hub = HUB
    arch = .365                               # radius of the wheel openings
    flare = (.012, .012)                      # how far the arches come out, front and rear
    flare_w = .13                             # over what width they fade
    arch_dy = .012                            # the opening's middle over the hub
    creases = ()                              # (curve of height by z, curve of depth by z, half width, side: +1 above)
    bonnet = None                             # function (x, z) -> height added
    front_dents = None                        # function (P) -> metres taken away (+)
    cab = None                                # dict: see green()

    def __init__(self):
        self.set()

    def set(self):
        pass

    def lower(self, P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        w = self.plan(z) - self.section(y - self.shoulder(z))
        for a, fl in zip(self.axles, self.flare):
            d = np.hypot(y - self.hub - self.arch_dy, z - a) - self.arch
            w = w + fl * (1 - smooth(0.012, self.flare_w, d)) * smooth(.12, .3, y)
        for line, depth, soft, side in self.creases:
            w = w - np.maximum(depth(z), 0) * smooth(-soft, soft, side * (y - line(z))) * (1 - smooth(.05, .30, side * (y - line(z))))
        side = (x - w) * .985
        top = self.deck(z) - self.crown(z) * (x / .8) ** 2
        if self.bonnet:
            top = top + self.bonnet(x, z)
        b = smax(side, (y - top) * .97, self.edge)
        front = (self.nose(y) + self.nose_bow[0] * x ** 2 + self.nose_bow[1] * x ** 6 - z) * .9
        b = smax(b, front, self.corner_f)
        rear = (z - self.tail(y) + self.tail_bow[0] * x ** 2 + self.tail_bow[1] * x ** 6) * .9
        b = smax(b, rear, self.corner_r)
        b = smax(b, self.floor(z) - y, self.lip)
        if self.front_dents:
            b = b + self.front_dents(P)
        return b

    def green(self, P, grow=0.0):
        """The cabin over the belt line."""
        c = self.cab
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        h = np.maximum(y - c["belt"], 0)
        w = c["plan"](z) - c["lean"] * h - c["curve"] * h ** 2
        g = (x - w) * .95
        roof = (y - c["roof"](z) + c["roof_crown"] * (x / .6) ** 2) * .98
        g = smax(g, roof, c["r_roof"])
        for (z0, y0), (z1, y1), bow, bulge, s in (c["screen"] + (-1,), c["back"] + (1,)):
            t = np.maximum((y - y0) / (y1 - y0), -.05)
            zz = z0 + (z1 - z0) * t - s * bow * x ** 2 * 1.0 + s * bulge * 4 * t * (1 - t)
            k = 1 / np.hypot(1, (z1 - z0) / (y1 - y0))
            g = smax(g, s * (z - zz) * k, c["r_pillar"] if s < 0 else c.get("r_back", c["r_pillar"]))
        return smax(g, c["belt"] - c.get("under", .05) - y, .01) - grow

    def __call__(self, P):
        b = self.lower(P)
        if self.cab:
            b = smin(b, self.green(P), self.cab.get("fillet", .02))
        extra = getattr(self, "extra", None)
        return extra(P, b) if extra else b
