"""A two-axle lorry: a cab over the engine and a box."""
import numpy as np

import carlib as c
from carlib import Curve, Mesh, smax, smooth
from kit import grown, view
from light import Vehicle, block, chair, lining, person, quad
from carlib import rot


class Lorry(Vehicle):
    name = "lorry"
    h = .036
    size = (2.45, 3.40, 8.60)
    lo, hi = (0, .30, -4.45), (1.32, 3.10, -2.20)
    axles, hub, arch, arch_dy, tyre, track = (-3.15, 2.55), .50, .585, .02, .30, 1.045
    truck = True
    budget = (1750, 760, 170)
    back = -2.42
    plan = Curve((-4.3, 1.20), (0, 1.20), (4.3, 1.20))
    floor = Curve((-4.3, .42), (4.3, .42))
    creases = ()

    def __call__(self, P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        w = 1.205 - .055 * smooth(1.75, 2.9, y) - .012 * smooth(1.60, 1.50, y)
        s = (x - w) * .99
        front = -4.30 + .155 * np.maximum(y - 1.62, 0) + .22 * np.maximum(y - 2.55, 0) + .05 * smooth(.75, .42, y) + .035 * x ** 2 + .045 * x ** 6
        s = smax(s, (front - z) * .97, .13)
        s = smax(s, z - self.back, .05)
        s = smax(s, y - 2.93 + .035 * x ** 2 + .10 * smooth(-3.4, -4.1, z), .12)
        return smax(s, self.floor(z) - y, .04)

    def set(self):
        ws = view("front", [(0, 1.60), (1.03, 1.60), (1.00, 2.46), (0, 2.48)], .07, front=-3.7)
        dlo = view("side", [(-4.03, 1.62), (-2.95, 1.62), (-2.95, 2.40), (-3.80, 2.40)], .06, out=.8)
        head = view("front", [(.70, .70), (1.12, .72), (1.12, .90), (.76, .90)], .025, front=-3.8)
        self.cuts = (
            ("seal", grown(dlo, .018), "body"), ("glass.a", dlo, "seal"),
            ("frit", grown(ws, .03), "body"), ("glass.s", ws, "frit"),
            ("head", head, "body"), ("blink_f", lambda P: 1.00 - P[:, 0], "head"), ("core", grown(head, -.022), "head"),
            ("grille", view("front", [(0, .98), (.80, .98), (.86, 1.02), (.80, 1.40), (0, 1.40)], .03, front=-3.8), "body"),
            ("trim.f", lambda P: np.maximum(P[:, 1] - .64, P[:, 2] + 3.70), "body"),
            ("trim.s", lambda P: np.minimum(np.hypot(P[:, 1] - .52, P[:, 2] + 3.15) - .645, np.maximum(P[:, 1] - .62, P[:, 2] + 2.0)), "body"),
        )
        self.lamps = ((.83, .81, .050), (.945, .81, .038))
        self.strips = (("head", [(.79, .875), (.88, .876), (.98, .876)], .014), ("blink_right", [(1.03, .76), (1.03, .86)], .05))
        self.grille_bars = ((1.05, 1.13, 1.21, 1.29, 1.36), .80)
        self.plates = ((0, .56), None)
        self.seams = (
            ("side", [(-3.97, 1.56), (-3.97, 1.25), (-3.80, 1.18)]), ("side", [(-2.86, 2.50), (-2.86, .90)]), ("side", [(-2.86, 2.50), (-3.74, 2.50)]),
            ("front", [(0, 1.50), (.98, 1.50)]), ("front", [(0, .69), (.62, .69), (.66, .93), (1.10, .94)]))
        self.handles = ((-2.98, 1.30),)
        self.mirror = ((1.345, 1.96, -4.10), (.080, .260, .055), np.array([1.15, 2.27, -4.02]))

    def inside(self, m, k):
        lining(m, self, k, 200, -4.4, 0, 1.2, .04)
        quad(m, "interior", (0, 1.25, -3.35), np.array([1.1, 0, 0]), np.array([0, 0, .85]), (0, 1, 0))
        c.slab("interior", (0, 1.46, -3.98), (1.08, .20, .20), .05, None, m, 1)
        c.slab("gap", (-.60, 1.70, -3.93), (.26, .05, .05), .02, None, m, 1)
        W, R = np.array([-.60, 1.72, -3.66]), rot(-42)
        a = np.linspace(0, 2 * np.pi, 19)[:-1]
        c.tube("black", np.column_stack([.23 * np.cos(a), .23 * np.sin(a), 0 * a]) @ R.T + W, .017, 5, m, closed=True)
        c.slab("black", W, (.21, .024, .012), .008, R, m, 1)
        for x in (-.60, .60):
            chair(m, (x, 1.52, -2.98))
        person(m, (-.60, 1.50, -3.00), [W + R @ np.array([.23 * np.cos(q), .23 * np.sin(q), .012]) for q in np.radians((160, 20))])

    def more(self, m, k, level):
        b = 4.30
        if level == 2:
            block(m, "box", (0, 2.22, 1.06), (1.225, 1.18, 3.24), level, .02)
            block(m, "under", (0, .80, 1.0), (.45, .20, 3.2), level, .02)
        else:
            block(m, "box", (0, 2.24, 1.06), (1.205, 1.14, 3.22), level, .012)
            for y in (1.085, 3.355):                                         # the frame of the box
                for z in (-2.155, 4.275):
                    block(m, "metal", (0, y, z), (1.225, .045, .025), level, .008)
                for s in (-1, 1):
                    block(m, "metal", (s * 1.20, y, 1.06), (.025, .045, 3.24), level, .008)
            for s in (-1, 1):
                for z in (-2.155, 4.275):
                    block(m, "metal", (s * 1.195, 2.22, z), (.030, 1.10, .025), level, .008)
                block(m, "under", (s * .38, .88, 1.0), (.05, .13, 3.25), level, .02)
                block(m, "black", (s * 1.10, .93, 2.55), (.13, .012, .62), level, .006)
                for y in (.56, .84):                                         # guard between the axles
                    block(m, "metal", (s * 1.13, y, .15), (.018, .055, 1.45), level, .01)
                block(m, "black", (s * .80, .70, -1.75), (.30, .24, .34), level, .05)
            block(m, "under", (0, .62, 2.55), (.80, .09, .09), level, .03)
            block(m, "black", (0, .57, 4.20), (1.12, .055, .04), level, .015)
            if level == 0:
                for s in (-1, 1):
                    block(m, "black", (s * 1.03, .52, 3.20), (.15, .20, .008), level, .005)              # mud flap
                    for x in (.10, .52):
                        c.tube("metal", [(s * x, 1.16, 4.315), (s * x, 3.28, 4.315)], .015, 6, m)
                        for y in (1.35, 2.2, 3.1):
                            block(m, "metal", (s * x, y, 4.31), (.05, .03, .014))
                    for y in (.60, .86):
                        block(m, "black", (s * 1.10, y, -2.62), (.09, .02, .16), level, .008)
                block(m, "gap", (0, 2.22, 4.303), (.006, 1.09, .002), level, .001)
                block(m, "under", (0, 1.7, -2.29), (.55, .75, .10), level, .04)
        for s, side in ((-1, "blink_left"), (1, "blink_right")):
            block(m, "tail", (s * .86, .79, 4.24), (.16, .065, .045), level, .012)
            block(m, side, (s * 1.09, .79, 4.24), (.055, .065, .045), level, .012)
        if level < 2:
            quad(m, "black", (0, .79, 4.245), np.array([.262, 0, 0]), np.array([0, .067, 0]), (0, 0, 1))
            P = np.array([(-.25, .735, 4.25), (.25, .735, 4.25), (.25, .845, 4.25), (-.25, .845, 4.25)])
            N = np.tile([0, 0, 1.0], (4, 1))
            m.add("plate", P, N, c.orient(P, N, np.array([[0, 1, 2], [0, 2, 3]])), np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]]))


make = Lorry
