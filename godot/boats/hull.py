"""The lines of a boat's hull and the solid made of them. Game's axes: x right, y up, -z forward, metres; y = 0 is the water
on which the boat lies at rest. The same lines give the game's physics and the hole in the water where the boat is
(export.py writes them to game/boat/boat_lines.gd)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jet"))
from shapes import curve                                             # noqa: E402


class Hull:
    """keel: [(u, z, y)], chine and sheer: [(u, z, x, y)], u from 0 (stern) to 1 (stem). `swell`: [(u, m)] how far the side
    bends outwards between chine and sheer. `belly`: the same for the bottom."""

    def __init__(self, keel, chine, sheer, swell, belly=((0, 0), (1, 0)), camber=.07):
        self.k, self.c, self.s = curve(keel), curve(chine), curve(sheer)
        self.swell, self.belly, self.camber = curve(swell), curve(belly), camber
        self._u = np.linspace(0, 1, 2001)
        self._sz = self.s(self._u)
        self._kz, self._cz = self.k(self._u), self.c(self._u)

    def half(self, u, n_low=7, n_side=9):
        """Points of the right side at u, from the keel over the chine to the sheer."""
        kz, ky = self.k(u)
        cz, cx, cy = self.c(u)
        sz, sx, sy = self.s(u)
        t = np.linspace(0, 1, n_low + 1)
        b = 4 * t * (1 - t) * self.belly(u)[0]
        low = np.stack([cx * t, ky + (cy - ky) * t - b, kz + (cz - kz) * t], 1)
        t = np.linspace(0, 1, n_side + 1)[1:]
        b = 4 * t * (1 - t) * self.swell(u)[0]
        side = np.stack([cx + (sx - cx) * t + b, cy + (sy - cy) * t, cz + (sz - cz) * t], 1)
        return np.concatenate([low, side])

    def sheer_at(self, z):
        """(half width, height) of the deck's edge at z."""
        o = np.argsort(self._sz[:, 0])
        return tuple(np.interp(z, self._sz[o, 0], self._sz[o, i]) for i in (1, 2))

    def deck(self, x, z):
        w, y = self.sheer_at(z)
        w = np.maximum(w, .02)
        return y + self.camber * w * (1 - np.clip(np.abs(x) / w, 0, 1) ** 2)

    def line(self, z):
        """keel's y, chine's x and y, sheer's x and y at z, for the game."""
        o = np.argsort(self._kz[:, 0])
        ky = np.interp(z, self._kz[o, 0], self._kz[o, 1])
        o = np.argsort(self._cz[:, 0])
        cx, cy = (np.interp(z, self._cz[o, 0], self._cz[o, i]) for i in (1, 2))
        sx, sy = self.sheer_at(z)
        if z < self._kz[:, 0].min():
            ky = np.interp(z, [self._sz[-1, 0], self._kz[-1, 0]], [self._sz[-1, 2], self._kz[-1, 1]])
            cx, cy = 0.0, max(ky, cy)
        return float(ky), float(cx), float(max(cy, ky)), float(sx), float(max(sy, ky))

    def width(self, z, y):
        """Half the hull's width at z and this height."""
        ky, cx, cy, sx, sy = self.line(z)
        return float(np.interp(y, [ky, max(cy, ky + 1e-4), max(sy, cy + 2e-4)], [0, cx, sx]))

    def volume(self, level=0.0, n=160):
        """Of water pushed away below `level`, and where its middle is along z."""
        zs = np.linspace(self._sz[:, 0].min(), self._sz[:, 0].max(), n)
        area = []
        for z in zs:
            ky, cx, cy, sx, sy = self.line(z)
            ys = np.linspace(min(ky, level), level, 30)
            w = np.interp(ys, [ky, max(cy, ky + 1e-4), max(sy, cy + 2e-4)], [0, cx, sx])
            area.append(2 * np.trapezoid(w, ys) if level > ky else 0.0)
        v = np.trapezoid(area, zs)
        return v, np.trapezoid(np.array(area) * zs, zs) / v

    def solid(self, name, mats, edge=.13, n=90, across=12):
        """The closed body: mats = [sides, bottom and stern, deck, the deck's edge], each only once (the cuts would mix them up)."""
        import shapes as s
        us = np.unique(np.concatenate([np.linspace(0, .9, n), np.linspace(.9, .999, 28)]))
        rings = []
        for u in us:
            h = self.half(u)
            w, y, z = h[-1]
            e = min(edge, w * .5)
            x = np.concatenate([[w - .004, w - e], np.linspace(w - e, -(w - e), across + 1)[1:-1], [-(w - e), -(w - .004)]])
            top = np.stack([x, y + self.camber * w * (1 - (x / max(w, 1e-6)) ** 2), np.full(len(x), z)], 1)
            left = h[::-1] * [-1, 1, 1]
            rings.append(np.concatenate([h, top, left[:-1]]))
        nh, nt = len(h), len(top)

        def mat(_i, j):
            if j < nh - 1 or j >= nh + nt:
                return 0
            return 2 if j in (nh - 1, nh, nh + nt - 2, nh + nt - 1) else 1
        return s.tube(name, rings, mats, mat, cap_mat=0)
