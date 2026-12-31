"""A delivery van: a short bonnet, two seats, a closed load space."""
import numpy as np

from carlib import Curve, smooth
from kit import behind_screen, corner_view, grown, screen_view, view
from light import Vehicle


class Van(Vehicle):
    name = "van"
    h = .028
    size = (1.98, 2.30, 5.40)
    lo, hi = (0, .14, -2.80), (1.10, 2.42, 2.80)
    axles, hub, arch, tyre, track = (-1.78, 1.65), .345, .398, .225, .845
    spokes = 6
    cabin = (None, -.42)
    bench = None
    lining, low = 260, .84

    def set(self):
        self.plan = Curve((-2.7, .87), (-2.2, .945), (-1.5, .968), (0, .972), (1.8, .972), (2.7, .955))
        self.shoulder = Curve((-2.7, .80), (-1.8, .95), (-.8, 1.02), (2.7, 1.02))
        self.section = Curve((-.85, .055), (-.62, .018), (-.44, .010), (-.24, .012), (-.08, .004), (0, 0), (.10, .008), (.22, .030), (.4, .08))
        self.deck = Curve((-2.7, .95), (-2.5, 1.03), (-2.1, 1.14), (-1.6, 1.22), (0, 1.26), (2.7, 1.26))
        self.crown = Curve((-2.7, .06), (-2.0, .06), (-1.4, .04), (2.7, .02))
        self.nose = Curve((.20, -2.56), (.32, -2.655), (.48, -2.70), (.70, -2.70), (.88, -2.665), (1.0, -2.59), (1.15, -2.36))
        self.nose_bow = (.12, .26)
        self.tail = Curve((.2, 2.68), (.35, 2.70), (1.0, 2.698), (2.3, 2.66))
        self.tail_bow = (.012, .03)
        self.floor = Curve((-2.7, .25), (-2.1, .22), (0, .22), (2.7, .30))
        self.edge, self.corner_f, self.corner_r, self.flare = .09, .075, .05, (.012, .008)
        self.creases = ((Curve((-1.6, .56), (0, .56), (2.7, .56)), Curve((-1.35, 0), (-1.1, .010), (0, .014), (.9, .012), (1.2, 0)), .03, -1), (Curve((-2, 1.21), (2.7, 1.21)), Curve((-2, 0), (2, 0)), .06, 1))
        self.cab = dict(belt=1.20, under=.30, plan=Curve((-2.0, .86), (-1.3, .915), (0, .942), (1.5, .942), (2.7, .925)), lean=.085, curve=.045,
                        roof=Curve((-1.9, 1.98), (-1.2, 2.20), (-.5, 2.285), (.6, 2.300), (1.8, 2.285), (2.7, 2.245)), roof_crown=.035, r_roof=.10, r_pillar=.07, r_back=.05,
                        screen=((-2.10, 1.16), (-1.18, 2.12), .16, .050), back=((2.695, 1.2), (2.655, 2.2), .012, .0), fillet=.05)
        dlo = behind_screen(self, view("side", [(-1.80, 1.235), (-.80, 1.255), (-.80, 1.945), (-1.05, 1.960), (-1.60, 1.7)], .035, out=.4), .075)
        ws = screen_view(self, 1.225, 2.045, .055)
        head = corner_view([(.60, .845), (.80, .820), (.98, .855), (1.04, 1.030), (.95, 1.060), (.80, .990), (.62, .925)], .018, -2.59, .55)
        tail = lambda P: np.maximum(view("front", [(.865, .93), (1.2, .93), (1.2, 1.46), (.865, 1.46)], .012, back=2.0)(P), 2.615 - P[:, 2])
        self.cuts = (
            ("seal", grown(dlo, .014), "body"), ("pillar", dlo, "seal"),
            ("glass.a", view("side", [(-3, 1), (-1.50, 1), (-1.50, 2.1), (-3, 2.1)]), "pillar"),
            ("glass.b", view("side", [(-1.465, 1), (.2, 1), (.2, 2.1), (-1.465, 2.1)]), "pillar"),
            ("frit", ws, "body"), ("glass.s", grown(ws, -.028), "frit"),
            ("head", head, "body"), ("blink_f", view("front", [(.76, 0), (2, 0), (2, .880), (.76, .872)]), "head"), ("core", grown(head, -.024), "head"),
            ("ring", grown(tail, .005), "body"), ("tail", tail, "ring"), ("blink_r", lambda P: np.abs(P[:, 1] - 1.30) - .045, "tail"),
            ("grille", view("front", [(0, .62), (.46, .62), (.54, .67), (.49, .80), (0, .80)], .022, front=-2.0), "body"),
            ("trim.f", lambda P: np.maximum(P[:, 1] - .475 - .03 * smooth(-2.6, -2.2, P[:, 2]), P[:, 2] + 2.12), "body"),
            ("trim.r", lambda P: np.maximum(P[:, 1] - .50, 2.02 - P[:, 2]), "body"),
            ("trim.s", lambda P: np.maximum(np.abs(P[:, 1] - .66) - .055, np.maximum(P[:, 2] - 1.16, -1.29 - P[:, 2])), "body"),
            ("trim.t", lambda P: np.maximum(np.abs(P[:, 1] - .66) - .055, 2.13 - P[:, 2]) + 9 * (P[:, 0] < .94), "body"),
        )
        self.lamps = ((.735, .915, .034),)
        self.strips = (("head", [(.64, .895), (.68, .930), (.74, .962), (.80, .985), (.86, 1.010)], .024), ("blink_right", [(.79, .858), (.84, .866), (.88, .880)], .014))
        self.grille_bars = ((.655, .71, .765), .48)
        self.plates = ((0, .555), (-.42, .70))
        self.seams = (
            ("side", [(-1.80, 1.20), (-1.62, .95), (-1.42, .70), (-1.33, .32)]), ("side", [(-.72, 2.02), (-.72, .32)]), ("side", [(-1.33, .32), (-.72, .32)]),
            ("side", [(-.72, 2.02), (.52, 2.02), (.52, .32), (-.72, .32)]), ("side", [(.56, 1.18), (2.45, 1.18)]),
            ("top", [(.80, -1.98), (.78, -2.2), (.70, -2.42), (.55, -2.50), (0, -2.54)]),
            ("rear", [(0, .53), (0, 2.16)]), ("rear", [(.82, .53), (.82, 2.02), (.74, 2.16), (0, 2.16)]))
        self.handles = ((-.90, 1.10), (-.56, 1.10))
        self.mirror = ((1.085, 1.42, -1.60), (.085, .155, .055), np.array([.93, 1.28, -1.64]))
        self.seat, self.dash, self.wheel_at = (.44, .92, -.72), (1.235, -1.50), (-.44, 1.225, -1.30)


make = Van
