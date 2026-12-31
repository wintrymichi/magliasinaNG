"""Fronts for the buildings that have none: blind blocks of plaster or concrete, large ones above all (michi, 2026-12-31: a picture of
the block of flats beside the railway at Agno, "ci sono diversi edifici così fixxali tutti").

facades.py leaves a building without openings when its walls do not fit its rules, and house_looks.blank_fronts only puts windows on
houses up to 700 m2, small barn windows where nothing else is known. Here such a building gets a front by its use, which the public
register of buildings knows (building_register.py): dwellings, shops and offices, schools and other public buildings, sports halls,
workshops and warehouses, garages, farm buildings, churches, technical buildings. Nothing is invented that has a name: no shop signs.

Called by house_looks for each house; draws with its window atlas. A building is blind when its openings cover less than BLIND of its walls.
Left blank on purpose (kind "-..."): under SMALL m2, lower than LOW, round (tanks, silos), towers, walls with neighbours all round, small
parts of other houses.
"""
import hashlib, math
import numpy as np
import shapely
import house_parts

BLIND = 0.02                   # of the wall area
SMALL, LOW = 14.0, 2.1         # m2 of plan, m of wall
EDGE = 0.5                     # m from the corners of a wall
FLOOR = 3.0                    # m
GLASS, FAR_OUT = 0.03, 0.06    # m in front of the wall: near, seen from far
FREE = (2.4, 3.6)              # m in front of an opening that must not be roofed
WHITE, DARK, STEEL, CONCRETE = (232, 230, 224), (62, 64, 68), (150, 153, 156), (150, 149, 145)
GATES = ((196, 199, 201), (150, 156, 162), (92, 108, 124), (188, 186, 176), (122, 60, 52), (74, 96, 82))
HOME = (1010, 1020, 1030, 1040, 1110, 1121, 1122, 1130, 1211, 1212)
OFFICE = (1220, 1230, 1231)
PUBLIC = (1261, 1262, 1263, 1264, 1273, 1275)
FARM = (1271, 1276, 1277, 1278)
UNITS = (1060, 1080, 1241, 1251, 1252, 1274)


def _u(key, salt=""):
    return int.from_bytes(hashlib.md5(f"{salt}:{key}".encode()).digest()[:4], "little") / 2 ** 32


def kind_of(use, area, tall, stone, floors, plan=None, corners=4):
    """What front a blind building gets; "-reason" for those that stay blank."""
    if area < SMALL:
        return "-small"
    if tall < LOW:
        return "-low"
    if plan is not None and corners >= 10 and 4 * math.pi * plan.area / plan.length ** 2 > 0.955:
        return "-round"
    if use == 1272:
        return "church" if area > 45 else "-tower"
    if tall > 2.2 * math.sqrt(area) + 3:
        return "-tower"
    if use in HOME:
        return "home"
    if use in OFFICE:
        return "office" if area >= 60 else "store"
    if use in PUBLIC:
        return "public" if area >= 60 else "store"
    if use == 1265:
        return "gym" if area >= 250 else "public" if area >= 60 else "store"
    if use == 1242:
        return "garage" if tall < 5.5 or area < 300 else "hall"
    if use in FARM:
        return "farm"
    if use in UNITS:
        if use in (1251, 1060) and floors >= 3 and tall / floors < 4.2 and area >= 150:
            return "office"
        return "hall" if area >= 180 else "store" if area >= 30 else "tech"
    if stone:                                                       # nothing in the register
        return "farm"
    if area >= 350:
        return "hall"
    if tall < 4.2:
        return "garage" if area < 160 else "store"
    return "home" if area >= 45 else "store"


class Face:
    """One upright plane of a building's walls: u along it, z up."""

    def __init__(self, t, n):
        nn = n.mean(0)
        nn[2] = 0
        self.n = nn / np.linalg.norm(nn)
        self.e = np.array([-self.n[1], self.n[0], 0.0])
        self.o = float((t[:, 0] @ self.n).max())
        U = np.stack([t @ self.e, t[:, :, 2]], 2)
        self.at0 = U.reshape(-1, 2).min(0)                           # near zero: 40 km from the origin the union loses its last digits
        P = shapely.polygons(U - self.at0)
        with np.errstate(all="ignore"):
            self.poly = shapely.union_all(shapely.buffer(P[shapely.area(P) > 1e-3], 0.02, join_style="mitre")).buffer(-0.02, join_style="mitre")
        self.inner = self.poly.buffer(-0.12, join_style="mitre")
        shapely.prepare(self.inner)
        self.u0, self.u1 = U[..., 0].min(), U[..., 0].max()
        self.L = self.u1 - self.u0
        self.taken = []

    def at(self, u, z, d=0.0):
        p = self.n * (self.o + d) + self.e * u
        p[2] = z
        return p

    def top(self, u):
        """The highest point of the wall at u, None beside it."""
        x = u - self.at0[0]
        c = self.poly.intersection(shapely.LineString([(x, -1), (x, 200)]))
        return None if c.is_empty else c.bounds[3] + self.at0[1]

    def fits(self, a, b, z0, z1, pad=0.12, foot=False):
        x, y = self.at0
        if not self.inner.contains(shapely.box(a - x, z0 - y + (0.3 if foot else 0), b - x, z1 - y)):
            return False
        return not any(a - pad < d and c - pad < b and z0 - pad < f and s - pad < z1 for c, d, s, f in self.taken)


class Front:
    """Puts the front on one building. ctx: house_looks.Context."""

    def __init__(self, ctx, q, key, hull, t, n, busy, use, floors, year, stone, atlas, lit, trim):
        self.X, self.q, self.key, self.hull = ctx, q, key, hull
        self.atlas, self.lit, self.trim = atlas, lit, trim
        self.use, self.floors, self.year = use, floors, year
        self.new = []                                               # (middle, direction, size, kind) as house_looks.Openings has them
        self.zt, self.zb = float(t[:, :, 2].max()), float(t[:, :, 2].min())
        self.faces = [Face(t[i], n[i]) for i in house_parts.planes(t, n, 0.35)]
        self.corners = len(self.faces)
        for f in self.faces:                                        # the few openings that are there
            if len(busy):
                on = (np.abs(busy @ f.n - f.o) < 0.6) & (busy @ f.e > f.u0) & (busy @ f.e < f.u1)
                f.taken += [(p @ f.e - 0.8, p @ f.e + 0.8, p[2] - 0.9, p[2] + 0.9) for p in busy[on]]
        self.area = hull.area
        self.kind = kind_of(use, hull.area, self.zt - self.zb, stone, floors, hull, self.corners)
        self.open = []
        if self.kind[0] != "-":
            for f in self.faces:
                if f.L < (0.9 if self.corners >= 10 else 1.7):              # (a curved front is a row of narrow planes)
                    continue
                us = np.linspace(f.u0 + 0.4, f.u1 - 0.4, max(3, min(40, int(f.L / 1.5))))
                f.g = [(u, self.ground(f, u)) for u in us]
                f.tops = np.array([f.top(u) or np.nan for u in us])
                f.clear = np.array([np.isfinite(z) and self.unroofed(f, u, z - 2) for u, z in zip(us, f.tops)])
                if f.clear.any() and np.isfinite(f.tops).any() and np.nanmax(f.tops - np.array([g for _, g in f.g])) > 2:
                    self.open.append(f)
            if not self.open:
                self.kind = "-enclosed"
            elif self.area < 40 and sum(f.clear.all() for f in self.open) < 3 and not use:
                self.kind = "-part"

    def ground(self, f, u):
        return float(self.X.ground(*f.at(u, 0, 0.6)[:2]))

    def unroofed(self, f, u, z):
        """Nothing stands in front of the wall there that is higher than z (a lower wing leaves the windows over it free)."""
        return self.X.roofed.over(np.array([f.at(u, 0, d)[:2] for d in FREE]), z) < 0.5

    # ---------------- pieces
    def quad(self, f, a, b, z0, z1, uv, col=(255, 255, 255), lit=False, d=GLASS, levels=(1, 2)):
        P = lambda d: np.array([[f.at(a, z0, d), f.at(b, z0, d), f.at(b, z1, d), f.at(a, z1, d)]])
        c = np.full((1, 4, 4), 255, np.uint8)
        c[..., :3] = col
        for v in levels:
            self.q.block(self.lit if lit else self.atlas, P(FAR_OUT if v == 2 else d), np.asarray(uv, float)[None], c, 4 if v == 1 else v)

    def box(self, f, a, b, z0, z1, d0, d1, col, far=False, level=0):
        """A plain box on the wall, without its back. far: its front is seen from afar too."""
        p = f.at
        F = np.array([(p(a, z0, d1), p(b, z0, d1), p(b, z1, d1), p(a, z1, d1)), (p(b, z0, d1), p(b, z0, d0), p(b, z1, d0), p(b, z1, d1)),
                      (p(a, z0, d0), p(a, z0, d1), p(a, z1, d1), p(a, z1, d0)), (p(a, z1, d1), p(b, z1, d1), p(b, z1, d0), p(a, z1, d0)),
                      (p(a, z0, d0), p(b, z0, d0), p(b, z0, d1), p(a, z0, d1))])
        uv = np.tile([(0.004, 0.004), (0.008, 0.004), (0.008, 0.008), (0.004, 0.008)], (5, 1, 1))
        c = np.full((5, 4, 4), 255, np.uint8)
        c[..., :3] = col
        self.q.block(self.atlas, F, uv, c, level)
        if far:
            self.q.block(self.atlas, F, uv, c, 2)

    def frame(self, f, a, b, z0, z1, col, r=0.07, d=0.06, sill=True):
        for x in ((a - r, a, z0, z1 + r), (b, b + r, z0, z1 + r), (a, b, z1, z1 + r)):
            self.box(f, *x, 0, d, col)
        if sill:
            self.box(f, a - r - 0.03, b + r + 0.03, z0 - 0.07, z0, 0, 0.13, CONCRETE)

    def note(self, f, a, b, z0, z1, kind):
        f.taken.append((a, b, z0, z1))
        self.new.append((f.at((a + b) / 2, (z0 + z1) / 2), f.n, (b - a, z1 - z0), kind))
        return True

    def can(self, f, a, b, z0, z1, door=False):
        """Room for an opening: wall behind, ground below, nothing in front."""
        g = [self.ground(f, u) for u in (a, (a + b) / 2, b)]
        if door and max(g) - min(g) > 0.45 or not door and z0 < max(g) + 0.45:
            return False
        return f.fits(a, b, z0, z1, foot=door) and all(self.unroofed(f, u, z0 - 0.3) for u in (a, b))

    def window(self, f, a, b, z0, z1, k, style, plain=False):
        if not self.can(f, a, b, z0, z1):
            return False
        lit = _u(k, "lit") < 0.25
        cell = "window_plain" if plain else "window%d" % int(_u(k, "pane") * 4)
        self.quad(f, a, b, z0, z1, self.X.uv[cell], lit=lit)
        self.frame(f, a, b, z0, z1, style["frame"])
        w, h = b - a, z1 - z0
        if style["sh"] is not None and w < 1.3:
            for u0, u1 in ((a - w / 2 - 0.07, a - 0.07), (b + 0.07, b + w / 2 + 0.07)):
                if f.fits(u0, u1, z0, z1, 0):
                    self.quad(f, u0, u1, z0 - 0.02, z1 + 0.02, self.X.uv["louvre"], style["sh"], d=0.05)
        elif style["blind"] is not None:
            dn = h * (0.12, 0.35, 0.6, 0.0)[int(_u(k, "down") * 4)]
            if dn:
                self.quad(f, a, b, z1 - dn, z1, self.X.uv["roller"], style["blind"], d=0.045, levels=(1,))
        return self.note(f, a, b, z0, z1, cell)

    def ribbon(self, f, z0, z1, k, col=DARK, pane=1.5, u0=None, u1=None, gap=0.0):
        """Panes side by side, as long as the wall lets them; gap: a pier after every 3."""
        a0, b0 = (f.u0 + EDGE + 0.3 if u0 is None else u0), (f.u1 - EDGE - 0.3 if u1 is None else u1)
        m = int((b0 - a0 + 0.01) // pane)
        if m < 1:
            if self.corners < 10 or f.L < 0.9 or u0 is not None:
                return 0
            a0, b0, m, pane, gap = f.u0 + 0.13, f.u1 - 0.13, 1, f.L - 0.26, 0      # one pane on each plane of a curved front
        us = a0 + (b0 - a0 - m * pane) / 2 + pane * np.arange(m + 1)
        good = [self.can(f, us[i] + 0.01, us[i + 1] - 0.01, z0, z1) and not (gap and i % 4 == 3) for i in range(m)]
        i, done = 0, 0
        while i < m:
            if not good[i]:
                i += 1
                continue
            j = i
            while j + 1 < m and good[j + 1]:
                j += 1
            for p in range(i, j + 1):
                self.quad(f, us[p], us[p + 1], z0, z1, self.X.uv["window_plain" if not gap else "window%d" % (3 if _u(k, p) < 0.6 else 1)],
                          lit=_u(f"{k}:{p}", "lit") < 0.12)
                if p > i:
                    self.box(f, us[p] - 0.035, us[p] + 0.035, z0, z1, 0, 0.055, col)
            self.frame(f, us[i], us[j + 1], z0, z1, col)
            self.note(f, us[i], us[j + 1], z0, z1, "ribbon")
            done += 1
            i = j + 1
        return done

    def gate(self, f, uc, w, h, col):
        z = min(self.ground(f, u) for u in (uc - w / 2, uc, uc + w / 2)) - 0.02
        if not self.can(f, uc - w / 2, uc + w / 2, z, z + h, True):
            return False
        a, b = uc - w / 2, uc + w / 2
        self.quad(f, a, b, z, z + h, self.X.new_uv["gate"], col)
        for x in ((a - 0.12, a, z, z + h + 0.12), (b, b + 0.12, z, z + h + 0.12), (a, b, z + h, z + h + 0.12)):
            self.box(f, *x, 0, 0.07, DARK, far=True)
        if h > 3:
            self.box(f, uc - 0.2, uc + 0.2, z + h + 0.35, z + h + 0.47, 0, 0.3, STEEL)               # a lamp over it
        return self.note(f, a, b, z, z + h, "gate")

    def door(self, f, uc, w, h, cell, col=(255, 255, 255), roof=0.0, frame=DARK, leaves=1):
        z = max(self.ground(f, u) for u in (uc - w / 2, uc + w / 2)) - 0.02
        if not self.can(f, uc - w / 2, uc + w / 2, z, z + h, True):
            return False
        a, b = uc - w / 2, uc + w / 2
        for i in range(leaves):
            uv = np.asarray(self.X.uv[cell], float)
            self.quad(f, a + w * i / leaves, a + w * (i + 1) / leaves, z, z + h, uv if i % 2 == 0 else uv[[1, 0, 3, 2]], col)
        self.frame(f, a, b, z, z + h, frame, sill=False)
        if roof and f.fits(a - 0.5, b + 0.5, z + h + 0.2, z + h + 0.45, 0):
            self.box(f, a - 0.5, b + 0.5, z + h + 0.2, z + h + 0.38, 0, roof, CONCRETE, level=1)
            f.taken.append((a - 0.5, b + 0.5, z + h + 0.2, z + h + 0.45))
        return self.note(f, a, b, z, z + h, cell)

    def grating(self, f, uc, w, z0, h, col=STEEL):
        if not self.can(f, uc - w / 2, uc + w / 2, z0, z0 + h):
            return False
        self.quad(f, uc - w / 2, uc + w / 2, z0, z0 + h, self.X.uv["louvre"], col)
        self.frame(f, uc - w / 2, uc + w / 2, z0, z0 + h, STEEL, 0.05, 0.05, False)
        return self.note(f, uc - w / 2, uc + w / 2, z0, z0 + h, "grating")

    def base(self, f, h, col):
        """A darker band at the foot, over the ground, open at the doors."""
        us = np.linspace(f.u0, f.u1, max(2, int(f.L / 2.0) + 1))
        for a, b in zip(us[:-1], us[1:]):
            ga, gb = self.ground(f, a + 0.05), self.ground(f, b - 0.05)
            runs = house_parts.without([(a, b)], [(c - 0.13, d + 0.13) for c, d, s, _ in f.taken if s < max(ga, gb) + h])
            for x0, x1 in runs:
                za, zb = (ga + (gb - ga) * (x - a) / (b - a) for x in (x0, x1))
                if not f.fits(x0 + 0.13, x1 - 0.13, max(za, zb) + 0.13, max(za, zb) + h, -1):
                    continue
                P = np.array([[f.at(x0, za - 0.3, 0.02), f.at(x1, zb - 0.3, 0.02), f.at(x1, zb + h, 0.02), f.at(x0, za + h, 0.02)]])
                c = np.full((1, 4, 4), 255, np.uint8)
                c[..., :3] = col
                self.q.block(self.atlas, P, np.array([[(0.004, 0.004), (0.008, 0.004), (0.008, 0.008), (0.004, 0.008)]]), c, 1)

    def pipes(self, f):
        """Downpipes at both ends of a front."""
        if f.L < 7:
            return
        for u in (f.u0 + 0.28, f.u1 - 0.28):
            top, g = f.top(u), self.ground(f, u)
            if top and top - g > 2.5 and f.fits(u - 0.05, u + 0.05, g + 0.4, top - 0.2, 0):
                self.box(f, u - 0.05, u + 0.05, g - 0.1, top - 0.02, 0.03, 0.13, STEEL)

    # ---------------- layouts
    def rows(self):
        """Bottoms of the floors, their height."""
        f = self.front
        g0 = float(np.median([g for _, g in f.g]))
        eave = float(np.nanpercentile(f.tops, 20))
        if eave - g0 < 2.2:
            eave = float(np.nanmax(f.tops))
        H = eave - 0.3 - g0
        k = self.floors if self.floors and 2.5 <= H / self.floors <= 4.0 else max(1, round(H / FLOOR))
        h = float(np.clip(H / k, 2.3, 4.2))
        top = max(float(np.nanmax(x.tops)) for x in self.open)
        low = min(min(g for _, g in x.g) for x in self.open)
        fb = eave - 0.3 - k * h
        return [fb + i * h for i in range(-int(max(0, (fb - low - 0.4) // h)) - 1, int((top - fb) // h) + 1)], h, fb

    def bays(self, f, bay):
        m = max(1, int((f.L - 2 * EDGE) / bay + 0.3))
        return [f.u0 + EDGE + (i + 0.5) * (f.L - 2 * EDGE) / m for i in range(m)]

    def main_front(self):
        c = np.array([self.hull.centroid.x, self.hull.centroid.y])
        r = self.X.road_at(c)
        way = lambda f: float(f.n[:2] @ r) if r is not None else 0.0
        self.front = max(self.open, key=lambda f: f.L ** 0.6 * (1 + 0.8 * way(f)) * (0.3 + f.clear.mean()) * (0.5 if np.ptp([g for _, g in f.g]) > 1.2 else 1))

    def draw(self):
        """-> the new openings"""
        if self.kind[0] == "-":
            return []
        self.main_front()
        getattr(self, "do_" + self.kind)()
        if self.new and self.kind not in ("farm", "church"):
            for f in self.open:
                self.base(f, 0.35 if self.kind in ("hall", "store", "tech", "garage") else 0.5, CONCRETE if self.kind != "home" else (138, 134, 128))
            self.pipes(self.front)
        return self.new

    def do_home(self):
        old = 0 < self.year < 1946
        flats = self.use in (1122, 1130, 1211, 1212) or self.area > 260
        u = _u(self.key, "sh")
        shut = ((58, 78, 62), (92, 66, 48), (104, 52, 46), (120, 122, 120))[int(_u(self.key, "leaf") * 4)]
        style = dict(sh=shut if old or (not flats and self.year < 1985 and u < 0.6) else None, frame=(168, 165, 158) if old else WHITE,
                     blind=((214, 212, 205), (178, 172, 160), (150, 148, 144), (120, 98, 80))[int(_u(self.key, "bl") * 4)])
        zs, h, fb = self.rows()
        w = 1.0 if old else 1.5 if self.year >= 1980 or flats else 1.2
        tall = min(1.35, h - 1.45)
        bay = 2.9 if old else 3.6 if flats else 3.2
        f = self.front
        us = self.bays(f, bay)
        # the entrance: in the middle bay that has level ground
        for uc in sorted(us, key=lambda x: abs(x - (f.u0 + f.u1) / 2)):
            if self.door(f, uc, 1.5 if flats else 1.05, 2.15, "door" if old or not flats and _u(self.key, "d") < 0.5 else "door_glass",
                         roof=0 if old else 1.1, leaves=2 if flats else 1):
                break
        sun = min(self.open, key=lambda x: x.n[1] - 0.01 * x.L * (np.nanmax(x.tops) - min(g for _, g in x.g)))                 # balconies look south
        rail = _u(self.key, "rail") < 0.5
        for f in self.open:
            for j, uc in enumerate(self.bays(f, bay)):
                for i, z in enumerate(zs):
                    k = f"{self.key}:{f.o:.0f}:{j}:{i}"
                    if f is not self.front and f is not sun and _u(f"{self.key}:{f.o:.0f}:{j}", "bay") < 0.15:
                        continue
                    if f is sun and not old and j % 3 != 2 and z > max(g for _, g in f.g) + 1.8 and (flats or self.year >= 1960):
                        if self.window(f, uc - 0.9, uc + 0.9, z + 0.08, z + min(2.2, h - 0.45), k, dict(style, sh=None)):
                            a, b = uc - (f.L - 2 * EDGE) / max(1, len(self.bays(f, bay))) / 2 + 0.2, 0
                            b = 2 * uc - a
                            self.box(f, a, b, z - 0.16, z, 0, 1.3, CONCRETE, True, 1)
                            f.taken.append((a, b, z - 0.16, z))
                            c = (206, 204, 198) if rail else DARK
                            self.box(f, a, b, z if rail else z + 0.92, z + 1.0, 1.22, 1.3, c, rail, 1)
                            if not rail:
                                for x in np.arange(a, b + 0.01, (b - a) / max(1, round((b - a) / 0.16))):
                                    self.box(f, x - 0.012, x + 0.012, z, z + 0.94, 1.25, 1.275, DARK)
                            for x in (a, b - 0.05):
                                self.box(f, x, x + 0.05, z if rail else z + 0.92, z + 1.0, 0, 1.22, c, False, 1)
                            continue
                    self.window(f, uc - w / 2, uc + w / 2, z + 0.92, z + 0.92 + tall, k, style)

    def do_office(self):
        zs, h, fb = self.rows()
        f = self.front
        g = max(g for _, g in f.g)
        top = min(3.0, h - 0.55)
        self.entrance(1.8, 2.3, 1.6)
        glass = self.use in (1230, 1231) or self.use == 1220 and _u(self.key, "glass") < 0.5
        if glass:
            for uc in self.bays(f, 3.1):
                a, b = uc - 1.3, uc + 1.3
                z = max(self.ground(f, a), self.ground(f, b)) + 0.25
                if f.fits(a, b, z, z + top - 0.25) and self.can(f, a, b, z + 0.25, z + top - 0.25):
                    self.quad(f, a, b, z, z + top - 0.25, self.X.new_uv["glazing"])
                    self.frame(f, a, b, z, z + top - 0.25, DARK, 0.06, 0.06, False)
                    self.note(f, a, b, z, z + top - 0.25, "glazing")
        for f in self.open:
            for i, z in enumerate(zs):
                self.ribbon(f, z + 0.95, z + min(0.95 + 1.45, h - 0.4), f"{self.key}:{f.o:.0f}:{i}", gap=0.0 if _u(self.key, "rib") < 0.6 else 1)
        self.more_doors()

    def entrance(self, w, h, roof):
        f = self.front
        for uc in sorted(self.bays(f, 2.6), key=lambda x: abs(x - (f.u0 + f.u1) / 2)):
            if self.door(f, uc, w, h, "door_glass", roof=roof, leaves=2):
                return True
        return False

    def more_doors(self):
        """A metal door on another side."""
        for f in self.open:
            if f is not self.front and f.L > 4 and self.door(f, f.u0 + 1.6 + _u(self.key, "md") * (f.L - 3.2), 1.0, 2.1, "door_metal"):
                return

    def do_public(self):
        zs, h, fb = self.rows()
        self.entrance(2.2, 2.4, 2.0)
        for f in self.open:
            for i, z in enumerate(zs):
                self.ribbon(f, z + 0.85, z + min(0.85 + 1.75, h - 0.35), f"{self.key}:{f.o:.0f}:{i}", WHITE if _u(self.key, "fr") < 0.5 else DARK, 1.25, gap=1)
        self.more_doors()

    def high_ribbon(self, f, h, col=DARK):
        eave = float(np.nanpercentile(f.tops, 20))
        g = max(g for _, g in f.g)
        if eave - g > h + 2.6:
            return self.ribbon(f, eave - 0.55 - h, eave - 0.55, f"{self.key}:{f.o:.0f}", col)
        return 0

    def do_gym(self):
        self.entrance(2.2, 2.3, 1.8)
        if not sum(self.high_ribbon(f, 1.6) for f in self.open):           # a low one: changing rooms, a club house
            return self.do_public()
        self.more_doors()

    def do_hall(self):
        f = self.front
        H = float(np.nanpercentile(f.tops, 20)) - float(np.median([g for _, g in f.g]))
        col = GATES[int(_u(self.key, "gate") * len(GATES))]
        h = float(np.clip(H - 1.6, 2.4, 4.2))
        w = min(4.0, max(2.8, h))
        us = self.bays(f, max(6.5, w + 1.8))
        want = 1 if len(us) < 3 else 2 if len(us) < 5 else 3
        got = 0
        for j in sorted(range(len(us)), key=lambda j: _u(f"{self.key}:{j // 2}", "g") + 0.1 * (j % 2)):
            if got < want and self.gate(f, us[j], w, h, col):
                got += 1
                self.door(f, us[j] + w / 2 + 1.1, 1.0, 2.1, "door_metal")
        if not got:                                                       # the ground falls along the front: another side
            for f in sorted(self.open, key=lambda x: -x.L)[:4]:
                if any(self.gate(f, u, 2.8, min(h, 3.0), col) for u in self.bays(f, 4.5)):
                    break
        for f in self.open:
            r = self.high_ribbon(f, 1.1 if H < 7 else 1.5)
            if H > 6.5 and r:                                             # the offices beside the hall: windows on one end
                u0 = f.u0 + EDGE + 0.3
                g = max(g for _, g in f.g)
                for i, z in enumerate(np.arange(g + 1.0, float(np.nanpercentile(f.tops, 20)) - 4.4, 3.0)):
                    self.ribbon(f, z, z + 1.3, f"{self.key}:{f.o:.0f}:o{i}", u0=u0, u1=u0 + min(0.35 * f.L, 9.0))
        for f in self.open:                                               # too low for a band over the gates
            if not any(m @ f.n > 0.99 and abs(p @ f.n - f.o) < 0.1 and k == "ribbon" for p, m, _, k in self.new):
                for uc in self.bays(f, 4.5):
                    z = float(np.nanpercentile(f.tops, 20)) - 1.15
                    self.window(f, uc - 0.75, uc + 0.75, z, z + 0.75, f"{self.key}:{uc:.0f}", dict(sh=None, blind=None, frame=DARK), True)
        self.more_doors()

    def do_store(self):
        f = self.front
        H = float(np.nanpercentile(f.tops, 20)) - float(np.median([g for _, g in f.g]))
        col = GATES[int(_u(self.key, "gate") * len(GATES))]
        for uc in sorted(self.bays(f, 4.0), key=lambda x: _u(f"{self.key}:{x:.0f}", "g")):
            if self.gate(f, uc, 2.7, float(np.clip(H - 0.7, 2.1, 3.0)), col):
                break
        else:
            any(self.door(x, u, 1.0, 2.05, "door_metal") for x in self.open for u in self.bays(x, 2.5))
        for f in self.open:
            z = float(np.nanpercentile(f.tops, 20)) - 1.1
            for j, uc in enumerate(self.bays(f, 3.6)):
                for i in range(max(1, int(H // 3.2))):
                    self.window(f, uc - 0.6, uc + 0.6, z - 3.0 * i, z - 3.0 * i + 0.7, f"{self.key}:{f.o:.0f}:{j}:{i}", dict(sh=None, blind=None, frame=DARK), True)

    def do_tech(self):
        any(self.door(f, u, 1.0, 2.05, "door_metal", (170, 176, 172)) for f in sorted(self.open, key=lambda f: f is not self.front) for u in self.bays(f, 1.9))
        for f in self.open[:3]:
            z = float(np.nanpercentile(f.tops, 20)) - 0.95
            self.grating(f, (f.u0 + f.u1) / 2, min(1.2, f.L - 1.1), z, 0.6)

    def do_garage(self):
        col = GATES[int(_u(self.key, "gate") * 4)]
        for f in sorted(self.open, key=lambda f: f is not self.front):
            m = int((f.L - 0.3) // 2.85)
            got = 0
            for i in range(m):
                uc = (f.u0 + f.u1) / 2 + (i - (m - 1) / 2) * 2.85
                top = f.top(uc)
                h = min(2.25, (top or 0) - self.ground(f, uc) - 0.3)
                got += h > 1.85 and bool(self.gate(f, uc, 2.45, h, col))
            if got:
                break
        else:
            self.do_store()
        for f in self.open:
            if f is not self.front and f.L > 4:
                z = float(np.nanpercentile(f.tops, 20)) - 0.95
                self.window(f, (f.u0 + f.u1) / 2 - 0.45, (f.u0 + f.u1) / 2 + 0.45, z, z + 0.55, f"{self.key}:{f.o:.0f}", dict(sh=None, blind=None, frame=DARK), True)

    def do_farm(self):
        f = self.front
        wood = ((116, 88, 62), (96, 76, 58), (134, 108, 80))[int(_u(self.key, "wood") * 3)]
        big = self.area > 70
        for uc in sorted(self.bays(f, 3.4), key=lambda x: abs(x - (f.u0 + f.u1) / 2)):
            if big and self.door(f, uc, 2.6, 2.6, "door", frame=(104, 96, 84), leaves=2) or self.door(f, uc, 1.05, 2.0, "door", frame=(150, 146, 138)):
                break
        for f in self.open:
            for j, uc in enumerate(self.bays(f, 3.4)):
                if _u(f"{self.key}:{f.o:.0f}:{j}", "bay") < 0.3:
                    continue
                t = f.top(uc)
                for i in range(2):
                    z = (t or 0) - 1.25 - 2.7 * i
                    self.window(f, uc - 0.38, uc + 0.38, z, z + 0.72, f"{self.key}:{f.o:.0f}:{j}:{i}", dict(sh=None, blind=None, frame=wood), True)

    def do_church(self):
        ends = sorted(self.open, key=lambda f: -(float(np.nanmax(f.tops)) - 0.1 * f.L))
        for f in ends:
            if self.door(f, (f.u0 + f.u1) / 2, 1.7, 2.7, "door", frame=(158, 156, 150), leaves=2):
                break
        for f in self.open:
            z = float(np.nanpercentile(f.tops, 20)) - 0.9
            h = float(np.clip((z - max(g for _, g in f.g)) * 0.4, 0.9, 2.4))
            for j, uc in enumerate(self.bays(f, 4.5)):
                self.window(f, uc - 0.45, uc + 0.45, z - h, z, f"{self.key}:{f.o:.0f}:{j}", dict(sh=None, blind=None, frame=(158, 156, 150)), True)
