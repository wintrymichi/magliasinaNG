"""A twelve-metre bus with a low floor: the yellow one of the towns. Its colours are a picture (make_liveries.py)."""
import numpy as np

import carlib as c
from carlib import Curve, rot, smax, smooth
from kit import grown, view
from light import Vehicle, block, chair, lining, person, quad, rider


class Bus(Vehicle):
    name = "bus"
    h = .050
    size = (2.55, 3.10, 11.80)
    lo, hi = (0, .20, -6.05), (1.40, 3.22, 6.05)
    axles, hub, arch, arch_dy, tyre, track = (-3.25, 2.65), .48, .560, .02, .28, 1.105
    truck = True
    budget = (1520, 850, 270)
    plan = Curve((-5.9, 1.26), (0, 1.262), (5.9, 1.26))
    floor = Curve((-5.9, .30), (5.9, .30))
    creases = ()
    posts = (-4.02, -2.55, -1.10, .35, 1.80, 3.25, 4.55)

    def __call__(self, P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        w = 1.268 - .050 * smooth(1.9, 3.1, y)
        s = x - w
        front = -5.90 + .085 * np.maximum(y - 1.15, 0) + .04 * x ** 2 + .055 * x ** 6 + .04 * smooth(.6, .3, y)
        s = smax(s, (front - z) * .98, .16)
        s = smax(s, z - 5.90 + .03 * np.maximum(y - 1.4, 0) + .012 * x ** 6, .10)
        s = smax(s, y - 2.985 + .02 * x ** 2, .14)
        return smax(s, self.floor(z) - y, .04)

    def set(self):
        ws = view("front", [(0, 1.02), (1.10, 1.02), (1.10, 2.48), (0, 2.50)], .09, front=-5.4)
        sign = view("front", [(0, 2.56), (1.02, 2.56), (1.02, 2.80), (0, 2.82)], .04, front=-5.4)
        band = view("side", [(-5.42, .98), (-4.30, .98), (-4.02, 1.16), (5.05, 1.16), (5.05, 2.50), (-5.42, 2.50)], .07, out=.9)
        rw = view("front", [(0, 1.72), (.98, 1.72), (.94, 2.46), (0, 2.46)], .07, back=5.2)
        head = view("front", [(.70, .66), (1.10, .68), (1.12, .88), (.80, .88)], .03, front=-5.4)
        tail = view("front", [(1.00, .84), (1.14, .84), (1.14, 1.42), (1.00, 1.42)], .02, back=5.2)
        gaps = lambda P: .035 - np.min([np.abs(P[:, 2] - q) for q in self.posts], axis=0)
        self.cuts = (
            ("seal", band, "body"), ("glass.a", lambda P: np.maximum(grown(band, -.025)(P), gaps(P)), "seal"),
            ("frit", grown(ws, .025), "body"), ("glass.s", ws, "frit"), ("display", sign, "body"),
            ("frit", grown(rw, .02), "body"), ("glass.r", rw, "frit"),
            ("head", head, "body"), ("blink_f", lambda P: 1.00 - P[:, 0], "head"), ("core", grown(head, -.024), "head"),
            ("ring", grown(tail, .010), "body"), ("tail", tail, "ring"), ("blink_r", lambda P: 1.25 - P[:, 1], "tail"),
            ("trim.f", lambda P: P[:, 1] - .42, "body"),
        )
        self.lamps = ((.845, .775, .048), (.945, .775, .036))
        self.strips = (("head", [(.80, .855), (.90, .857), (.98, .858)], .014), ("blink_right", [(1.03, .73), (1.03, .84)], .045))
        self.plates = ((0, .56), (0, .62))
        low, top = .46, 1.09
        self.seams = tuple(("side", [(z, low), (z, top)]) for z in (-4.12, -2.35, -.9, .6, 1.72, 3.58, 4.9)) + (
            ("side", [(-2.35, top), (1.72, top)]), ("front", [(0, .95), (1.1, .95)]), ("rear", [(0, .75), (.92, .75), (.92, 1.60), (0, 1.60)]))
        self.mirror = ((1.36, 2.10, -5.93), (.085, .200, .050), np.array([1.13, 2.52, -5.62]))

    def inside(self, m, k):
        lining(m, self, k, 330, -5.95, 6, .60, .035)
        quad(m, "interior", (0, .62, 0), np.array([1.20, 0, 0]), np.array([0, 0, 5.75]), (0, 1, 0))
        c.slab("interior", (-.45, 1.02, -5.45), (.72, .20, .20), .06, None, m, 1)
        W, R = np.array([-.62, 1.30, -5.13]), rot(-50)
        a = np.linspace(0, 2 * np.pi, 19)[:-1]
        c.tube("black", np.column_stack([.23 * np.cos(a), .23 * np.sin(a), 0 * a]) @ R.T + W, .017, 5, m, closed=True)
        c.slab("black", W, (.21, .024, .012), .008, R, m, 1)
        chair(m, (-.62, 1.10, -4.45))
        person(m, (-.62, 1.08, -4.47), [W + R @ np.array([.23 * np.cos(q), .23 * np.sin(q), .012]) for q in np.radians((160, 20))])
        quad(m, "interior", (-.62, 1.25, -4.12), np.array([.55, 0, 0]), np.array([0, .60, 0]), (0, 0, 1))
        rows = [-2.9, -2.1, -.4, .4, 1.2, 2.9, 3.7, 4.5]
        for i, z in enumerate(rows):
            for s in (-1, 1):
                if s > 0 and -.8 < z < 1.0:                  # room at the middle door
                    continue
                c.slab("seat", (s * .78, 1.03, z - .20), (.42, .045, .20), .03, None, m, 1)
                c.slab("seat", (s * .78, 1.36, z + .05), (.42, .33, .035), .03, rot(8), m, 1)
        for x, z, cloth, turn in ((-.95, -2.95, "seat", 35), (.95, -2.15, "black", -40), (-.95, .35, "black", 20), (-.62, 2.85, "interior", 0), (.95, 3.65, "seat", -25)):
            rider(m, (x, 1.06, z - .08), cloth, turn)
        for x, z in ((-.33, -2.4), (.33, -3.0), (.33, .9), (-.33, .1), (.33, 2.4)):
            c.tube("metal", [(x, .62, z), (x, 2.85, z)], .017, 5, m, caps=False)

    def more(self, m, k, level):
        for z, long, high in ((-1.9, 1.15, .13), (3.9, 1.45, .10)):            # cooling, and what the engine needs
            block(m, "paint", (0, 2.97 + high / 2, z), (.84, high / 2 + .05, long), level, .05)
        if level < 2:
            for z in (-4.80, -.15):                          # doors, on the right side only
                x = float(k.on_side([z], [1.0])[0][0])
                block(m, "gap", (x - .004, 1.44, z), (.010, 1.06, .64))
                for q in (-.32, .32):
                    block(m, "black", (x + .003, 1.44, z + q), (.012, 1.04, .30), level, .008)
                    quad(m, "glass", (x + .017, 1.44, z + q), np.array([0, 0, .265]), np.array([0, .97, 0]), (1, 0, 0))
        else:
            for z in (-4.80, -.15):
                quad(m, "black", (1.275, 1.44, z), np.array([0, 0, .62]), np.array([0, 1.04, 0]), (1, 0, 0))


make = Bus
