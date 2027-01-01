"""The jet's lines and where each surface lies on its one picture. Our own design, no real aircraft: a single engine, two
canted fins, a cranked wing and small foreplanes on the shoulders of the side intakes."""
import numpy as np

from shapes import curve

# z: half width, top, widest at, bottom, how square
FUSE = [(-7.42, .012, 1.812, 1.80, 1.788, 2), (-7.2, .070, 1.872, 1.80, 1.735, 2), (-6.6, .215, 2.01, 1.81, 1.60, 2),
        (-5.6, .400, 2.20, 1.86, 1.43, 2), (-4.6, .520, 2.36, 1.92, 1.32, 2.1), (-3.6, .610, 2.47, 1.96, 1.25, 2.2),
        (-2.4, .720, 2.55, 1.99, 1.19, 2.4), (-1.0, .900, 2.66, 2.00, 1.15, 2.5), (.5, 1.08, 2.72, 2.00, 1.13, 2.6),
        (2.0, 1.16, 2.68, 2.00, 1.14, 2.6), (3.4, 1.10, 2.60, 1.97, 1.18, 2.5), (4.5, .88, 2.54, 1.92, 1.22, 2.25),
        (5.6, .645, 2.505, 1.87, 1.235, 2)]
fuse = curve(FUSE)
NOSE, TAIL = -7.42, 5.6
GIRTH = 7.2                      # metres of the picture for once round the fuselage

# x: leading edge, trailing edge, y, thickness of the chord
WING = [(.80, -1.10, 4.10, 2.02, .048), (2.60, 1.15, 4.10, 1.99, .044), (4.62, 2.78, 3.92, 1.95, .036)]
CANARD = [(1.22, -2.10, -.82, 2.26, .05), (2.72, -1.05, -.52, 2.30, .036)]
FIN = [(-.10, 2.55, 5.35, 0, .046), (2.25, 4.55, 5.78, 0, .032)]          # "x" is the height over the boom here
FIN_FOOT, CANT = (1.06, 2.22, 0.0), 24.0

# intakes: z, x of the middle, half width, top, middle, bottom, squareness
INTAKE = [(-2.35, 1.13, .325, 2.29, 1.84, 1.36, 5), (-1.6, 1.12, .345, 2.31, 1.84, 1.32, 5), (-.4, 1.06, .39, 2.30, 1.84, 1.27, 4.5),
          (1.0, .95, .42, 2.27, 1.86, 1.25, 4), (2.3, .82, .40, 2.24, 1.90, 1.32, 3.5), (3.3, .70, .34, 2.18, 1.92, 1.45, 3)]
BOOM = [(.9, 1.02, .02, 2.05, 2.03, 2.01, 2), (1.7, 1.05, .13, 2.19, 2.04, 1.92, 2.6), (3.0, 1.07, .20, 2.25, 2.04, 1.84, 3),
        (5.0, 1.05, .17, 2.24, 2.06, 1.88, 3), (5.95, 1.02, .05, 2.17, 2.10, 2.04, 2.4)]
# canopy: z, half width at the sill, top
CANOPY = [(-5.02, .03, 2.36), (-4.75, .20, 2.50), (-4.3, .355, 2.745), (-3.8, .435, 2.915), (-3.2, .47, 3.01), (-2.6, .465, 3.02),
          (-2.0, .42, 2.945), (-1.4, .34, 2.83), (-.8, .20, 2.72), (-.45, .06, 2.68)]

SIZE = 16.0                      # metres that the picture shows, both ways


def angle(p):
    """Round the fuselage, 0 at the bottom, .25 the right side, .5 the top, .75 the left."""
    p = np.asarray(p, float)
    w, top, mid, bot, _ = np.moveaxis(fuse(p[..., 2]), -1, 0)
    y = p[..., 1] - mid
    y = np.where(y > 0, y / (top - mid), y / (mid - bot))
    return (np.arctan2(y, p[..., 0] / w) / (2 * np.pi) + .25) % 1.0


# where things lie on the picture: (u0, v0) in metres; see `place`
SPOTS = {"fuse": (.1, .1), "wing_top": (.1, 7.5), "wing_low": (5.6, 7.5), "fin_r": (11.1, 7.5), "fin_l": (12.4, 9.95), "fin_in": (12.4, 12.4),
         "canard_top": (13.3, .1), "canard_low": (13.3, 1.9), "boom_side": (.1, 14.9), "boom_top": (5.4, 14.9),
         "intake_r": (.1, 11.6), "intake_l": (.1, 13.1), "intake_top": (6.2, 11.6), "intake_low": (6.2, 13.1), "misc": (13.3, 3.7)}


def place(region, P, middle):
    """Metres on the picture for the points P of a face whose centre is `middle`."""
    P = np.asarray(P, float)
    u0, v0 = SPOTS[region]
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    if region == "fuse":
        a, m = angle(P), angle(np.asarray(middle))
        a = m + (a - m + .5) % 1.0 - .5
        return np.stack([u0 + z - NOSE, v0 + a * GIRTH], -1)
    if region.startswith("wing"):
        return np.stack([u0 + z + 1.15, v0 + np.abs(x) - .75], -1)
    if region.startswith("fin"):
        return np.stack([u0 + z - 2.45, v0 + y + .1], -1)
    if region.startswith("canard"):
        return np.stack([u0 + z + 2.15, v0 + np.abs(x) - 1.15], -1)
    if region in ("intake_r", "intake_l"):
        return np.stack([u0 + z + 2.7, v0 + y - 1.1], -1)
    if region.startswith("intake"):
        return np.stack([u0 + z + 2.7, v0 + np.abs(x) - .3], -1)
    if region == "boom_side":
        return np.stack([u0 + z - .8, v0 + y - 1.75], -1)
    if region == "boom_top":
        return np.stack([u0 + z - .8, v0 + np.abs(x) - .75], -1)
    return np.stack([u0 + (z * .2) % 2.0, v0 + .3 + 0 * x], -1)
