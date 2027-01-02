"""What makes a patrol car: a bar with blue lamps on the roof, dark arches, rails, an aerial. Its stripes are a picture (make_liveries.py)."""
import numpy as np

import carlib as c
from carlib import Mesh, box, rot, smax
from light import block, lump


def light_bar(m, k, level, z=-.10, half=.52):
    """The bar: a dark foot and a blue cover that is narrower at the top; seen from the side it is a trapeze."""
    y = float(k.on_top([0], [z])[0][1])
    if level:
        block(m, "black", (0, y + .018, z), (half * .90, .030, .100), level)
        block(m, "blue", (0, y + .095, z), (half, .050, .125), level)
        return
    block(m, "black", (0, y + .018, z), (half * .90, .034, .100), 0, .012)
    f = lambda P: smax(box(P - (0, y + .098, z), (0, 0, 0), (half, .054, .155), .03), (np.abs(P[:, 2] - z) - .150 + .75 * (P[:, 1] - y - .05)) * .8, .012)
    lump(m, "blue", f, (-half - .05, y + .02, z - .2), (half + .05, y + .18, z + .2), .020, 260)
    for s in (-1, 1):                                      # the ribs that hold the cover
        block(m, "black", (s * half * .36, y + .100, z), (.012, .056, .128), 1)


def aerial(m, k, z):
    y = float(k.on_top([0], [z])[0][1])
    c.tube("black", [(0, y - .01, z), (0, y + .05, z + .02), (0, y + .30, z + .14)], .006, 4, m, caps=False)


def rails(m, k, z0, z1, x=.60):
    """Bright rails along the roof, on both sides."""
    z = np.linspace(z0, z1, 7)
    P = k.on_top(np.full(7, x), z)
    P[1:-1, 1] += .040
    half = Mesh()
    c.tube("metal", P, .015, 5, half, caps=True)
    m.merge(half.mirrored())
