"""A twelve-metre country coach with a high floor: the white and green one of the Blenio valley and the yellow one of the other valleys."""
import numpy as np

import carlib as c
from bus import Bus
from carlib import Curve, rot, smax, smooth
from kit import grown, view
from light import block, chair, lining, person, quad, rider


class Coach(Bus):
    name = "coach"
    size = (2.55, 3.38, 12.10)
    lo, hi = (0, .20, -6.25), (1.40, 3.50, 6.25)
    axles, hub, arch, arch_dy, tyre, track = (-3.35, 2.95), .50, .580, .02, .29, 1.10
    plan = Curve((-6.05, 1.26), (0, 1.262), (6.05, 1.26))
    floor = Curve((-6.05, .32), (6.05, .32))
    posts = (-4.15, -2.60, -1.00, .60, 2.20, 3.80)

    def __call__(self, P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        w = 1.272 - .075 * smooth(1.9, 3.35, y) - .020 * smooth(.8, .3, y)
        s = x - w
        front = -6.05 + .135 * np.maximum(y - 1.10, 0) + .10 * np.maximum(y - 2.55, 0) + .075 * x ** 2 + .070 * x ** 6 + .05 * smooth(.62, .30, y)
        s = smax(s, (front - z) * .97, .20)
        s = smax(s, z - 6.05 + .035 * np.maximum(y - 1.4, 0) + .03 * x ** 2 + .020 * x ** 6, .16)
        s = smax(s, y - 3.235 + .035 * x ** 2 + .05 * smooth(-5.0, -5.9, z), .17)
        return smax(s, self.floor(z) - y, .05)

    def set(self):
        ws = view("front", [(0, 1.20), (1.12, 1.20), (1.10, 2.66), (0, 2.68)], .10, front=-5.3)
        sign = view("front", [(0, 2.74), (.98, 2.74), (.96, 2.96), (0, 2.98)], .04, front=-5.3)
        band = view("side", [(-5.45, 1.22), (-4.45, 1.22), (-4.15, 1.62), (5.30, 1.62), (5.30, 2.78), (-5.30, 2.78)], .08, out=.9)
        rw = view("front", [(0, 2.02), (1.00, 2.02), (.96, 2.74), (0, 2.74)], .07, back=5.2)
        head = view("front", [(.66, .70), (1.06, .74), (1.16, .82), (1.14, .98), (.98, .98), (.70, .84)], .03, front=-5.2)
        tail = view("front", [(.94, .80), (1.15, .86), (1.15, 1.44), (1.02, 1.44), (1.00, 1.02), (.86, .92)], .02, back=5.2)
        gaps = lambda P: .035 - np.min([np.abs(P[:, 2] - q) for q in self.posts], axis=0)
        self.cuts = (
            ("seal", band, "body"), ("glass.a", lambda P: np.maximum(grown(band, -.025)(P), gaps(P)), "seal"),
            ("frit", grown(ws, .030), "body"), ("glass.s", ws, "frit"), ("display", sign, "body"),
            ("frit", grown(rw, .02), "body"), ("glass.r", rw, "frit"),
            ("head", head, "body"), ("blink_f", lambda P: np.minimum(1.035 - P[:, 0], .915 - P[:, 1]), "head"), ("core", grown(head, -.022), "head"),
            ("ring", grown(tail, .010), "body"), ("tail", tail, "ring"), ("blink_r", lambda P: 1.28 - P[:, 1], "tail"),
            ("trim.f", lambda P: P[:, 1] - .40, "body"),
        )
        self.lamps = ((.800, .800, .046), (.925, .815, .046))
        self.strips = (("head", [(.72, .850), (.82, .885), (.92, .925)], .014), ("blink_right", [(1.085, .86), (1.085, .95)], .045))
        self.plates = ((0, .58), (0, 1.00))
        low, top = .44, 1.18
        self.seams = tuple(("side", [(z, low), (z, top)]) for z in (-2.55, -1.35, -.15, 1.05, 2.15, 3.75, 5.0)) + (
            ("side", [(-2.55, top), (2.15, top)]), ("side", [(3.75, top), (5.0, top)]),
            ("front", [(0, 1.08), (1.14, 1.08)]), ("front", [(0, .70), (.62, .70)]), ("rear", [(0, .74), (.80, .74), (.80, 1.86), (0, 1.86)]))
        self.mirror = ((1.40, 2.22, -6.10), (.085, .240, .060), np.array([1.12, 2.80, -5.66]))

    def inside(self, m, k):
        lining(m, self, k, 330, -6.1, 6.1, .60, .035)
        up = 1.00                                            # the floor behind the driver, over the luggage
        quad(m, "interior", (0, .78, -5.1), np.array([1.18, 0, 0]), np.array([0, 0, .75]), (0, 1, 0))
        quad(m, "interior", (0, up, .78), np.array([1.20, 0, 0]), np.array([0, 0, 5.13]), (0, 1, 0))
        quad(m, "interior", (0, .89, -4.35), np.array([1.18, 0, 0]), np.array([0, .11, 0]), (0, 0, -1))
        c.slab("interior", (-.40, 1.20, -5.50), (.78, .20, .22), .06, None, m, 1)
        W, R = np.array([-.62, 1.50, -5.16]), rot(-50)
        a = np.linspace(0, 2 * np.pi, 19)[:-1]
        c.tube("black", np.column_stack([.23 * np.cos(a), .23 * np.sin(a), 0 * a]) @ R.T + W, .017, 5, m, closed=True)
        c.slab("black", W, (.21, .024, .012), .008, R, m, 1)
        chair(m, (-.62, 1.30, -4.50))
        person(m, (-.62, 1.28, -4.52), [W + R @ np.array([.23 * np.cos(q), .23 * np.sin(q), .012]) for q in np.radians((160, 20))])
        for z in np.arange(-3.5, 5.4, .88):
            for s in (-1, 1):
                if s > 0 and -.2 < z < 1.3:                  # the stairs of the second door
                    continue
                c.slab("seat", (s * .76, up + .42, z - .20), (.43, .045, .20), .03, None, m, 1)
                c.slab("seat", (s * .76, up + .82, z + .07), (.43, .40, .040), .035, rot(12), m, 1)
        for x, z, cloth, turn in ((-.97, -2.62, "seat", 35), (.97, -1.74, "black", -40), (-.97, .02, "black", 20), (.97, 1.78, "interior", -15), (-.55, 3.54, "seat", -25)):
            rider(m, (x, up + .44, z - .08), cloth, turn)

    def more(self, m, k, level):
        block(m, "paint", (0, 3.27, .55), (.86, .11, 1.25), level, .06)
        for z, half in ((-5.02, .44), (.52, .56)):           # doors, on the right side only
            lo, hi = .46, 2.66
            mid, high = (lo + hi) / 2, (hi - lo) / 2
            if level == 2:
                quad(m, "black", (1.279, mid, z), np.array([0, 0, half]), np.array([0, high, 0]), (1, 0, 0))
                continue
            x = float(k.on_side([z], [1.3])[0][0])
            block(m, "gap", (x - .004, mid, z), (.010, high + .02, half + .02))
            leaves = ((0, half),) if half < .5 else ((-half / 2, half / 2), (half / 2, half / 2))
            for q, w in leaves:
                block(m, "black", (x + .003, mid, z + q), (.012, high, w - .012), level, .008)
                quad(m, "glass", (x + .017, mid, z + q), np.array([0, 0, w - .065]), np.array([0, high - .08, 0]), (1, 0, 0))


make = Coach
