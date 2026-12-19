"""Second round of hand-made buildings, group 2 (v3.4, 2026-12-19, michi: "modella altre case manualmente", "fai 4
thread e fanne 12"): the old square of Agno (the pharmacy, the restaurant bar and the café on the Strada Regina), the
Casa Paladina hotel at Pura and the primary school of Caslano.

The houses are dressed with pura_cantonale's engine (its spec format, dati/scuole_paladina_agno.json, its House with
the windows, shops, signs, awnings, balconies of the Pura houses) under this step's own group, shape and material
names. This module adds what the three places need beyond Pura:
- "auto": windows on every wall of a house that no spec facade covers (the backs and sides the photos never show, and
  all of the school, which has no open street photo): the walls are grouped into planes, and windows are laid storey
  by storey where a window and the wall above it fit inside the wall triangles ("style": shutter, roll or ribbon);
- "rustic": a rusticated stone ground floor (grey slabs with sunk joints) in front of the wall; "lift" on any item puts
  it that far in front of the wall (shop windows in a stone cladding);
- "veranda": a glazed veranda on the front of a hotel, with a striped awning;
- free-standing extras: "panels" (solar panels on a flat roof), "umbrella", "table", "court" (a bocce court).

Every name on a sign is a parody (michi 2026-12-18): Farmacia San Provina, Ristorante Bar Soldate, Caffè Centrali,
Casa Paladino. A finishing step after the 2026-12-18 hand-made steps; alone:
    python build_level.py --finish scuole_paladina_agno
Not idempotent: it refuses a level that has its shapes already.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw
import da_renato as dr
import pura_cantonale as pc
from config import PROJECT

GROUP = "scuole_paladina_agno"
SPEC = os.path.join(PROJECT, "dati", "scuole_paladina_agno.json")


def _pictures(A, rng):
    # the green pharmacy cross (lit, a darker rim)
    im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for c, e in (((30, 120, 60), 0), ((70, 200, 90), 16)):
        d.rectangle([100 + e, 10 + e, 200 - e, 290 - e], fill=c)
        d.rectangle([10 + e, 100 + e, 290 - e, 200 - e], fill=c)
    A.put("green_cross", im)
    # cut letters of the pharmacy on its stone ground floor (dark bronze on nothing)
    im = Image.new("RGBA", (1800, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = dr._font(pc.INTER_SB, 108)
    d.text((900, 80), "FARMACIA SAN PROVINA", font=f, fill=(58, 52, 44, 255), anchor="mm")
    A.put("farmacia_letters", im)
    # the café's script sign: dark red italic words on its orange band
    im = Image.new("RGBA", (1400, 260), (232, 140, 48, 255))
    d = ImageDraw.Draw(im)
    fs = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf"
    d.text((700, 130), "Caffè Bar Centrali", font=dr._font(fs if os.path.exists(fs) else pc.INTER_B, 150),
           fill=(150, 34, 30), anchor="mm")
    A.put("centrali_script", im)
    # a solar panel (dark blue cells, thin silver grid) and a patio umbrella cloth
    im = Image.new("RGB", (256, 128), (28, 36, 64))
    d = ImageDraw.Draw(im)
    for x in range(0, 256, 21):
        d.line([(x, 0), (x, 127)], fill=(120, 130, 150), width=2)
    for y in range(0, 128, 21):
        d.line([(0, y), (255, y)], fill=(120, 130, 150), width=2)
    d.rectangle([0, 0, 255, 127], outline=(170, 175, 180), width=4)
    A.put("solar", im)
    # restaurant windows: a warm room, half curtains on a brass rod, tables with white cloths
    for k in range(2):
        im = Image.new("RGB", (512, 400), (70, 48, 36))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 511, 170], fill=(120, 86, 60))
        for x in range(30 + 60 * k, 512, 150):
            d.ellipse([x, 20, x + 40, 50], fill=(250, 220, 150))
            d.rectangle([x - 30, 250, x + 80, 290], fill=(236, 232, 224))
            d.rectangle([x - 25, 290, x + 75, 330], fill=(200, 196, 190))
        for x in range(0, 512, 18):
            d.rectangle([x, 220, x + 12, 399], fill=(232, 224, 206))
        d.rectangle([0, 214, 511, 222], fill=(186, 150, 70))
        A.put(f"rest{k}", im)
    # bocce sand (fine pale gravel)
    a = np.clip(rng.normal(196, 10, (128, 256, 1)) + np.array([8, 0, -18]), 0, 255).astype(np.uint8)
    A.put("bocce", Image.fromarray(a, "RGB"))


# ------------------------------------------------------------------ walls grouped into planes
def wall_planes(tris, min_area=4.0):
    """The vertical wall triangles grouped into planes: (n (out), t, offset, [triangles in (u, z)], u0, u1)."""
    groups = []
    for T in tris:
        T = np.asarray(T, float)
        n = np.cross(T[1] - T[0], T[2] - T[0])
        ln = np.linalg.norm(n)
        if ln < 1e-6 or abs(n[2]) / ln > 0.08:
            continue
        n2 = n[:2] / np.linalg.norm(n[:2])
        off = float(T[:, :2].mean(0) @ n2)
        for g in groups:
            if g["n"] @ n2 > 0.995 and abs(g["off"] - off) < 0.2:
                g["T"].append(T)
                g["A"] += ln / 2
                break
        else:
            groups.append({"n": n2, "off": off, "T": [T], "A": ln / 2})
    out = []
    for g in groups:
        if g["A"] < min_area:
            continue
        n = g["n"]
        t = np.array([-n[1], n[0]])
        uz = [np.c_[T[:, :2] @ t, T[:, 2]] for T in g["T"]]
        # runs along u (one plane can hold walls far apart)
        iv = sorted((float(q[:, 0].min()), float(q[:, 0].max()), k) for k, q in enumerate(uz))
        runs = []
        for a, b, k in iv:
            if runs and a <= runs[-1][1] + 0.3:
                runs[-1][1] = max(runs[-1][1], b)
                runs[-1][2].append(k)
            else:
                runs.append([a, b, [k]])
        for a, b, ks in runs:
            out.append({"n": n, "t": t, "off": g["off"], "uz": [uz[k] for k in ks], "u0": a, "u1": b})
    return out


EAVE_CLEAR = 1.0         # m from a window's top to the wall top (under the eaves)


def _inside(uz, p):
    """(u, z) inside one of the plane's triangles."""
    for q in uz:
        (x1, y1), (x2, y2), (x3, y3) = q
        d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
        if abs(d) < 1e-9:
            continue
        l1 = ((y2 - y3) * (p[0] - x3) + (x3 - x2) * (p[1] - y3)) / d
        l2 = ((y3 - y1) * (p[0] - x3) + (x1 - x3) * (p[1] - y3)) / d
        if l1 >= -1e-6 and l2 >= -1e-6 and l1 + l2 <= 1 + 1e-6:
            return True
    return False


class House(pc.House):
    def walls(self, tris, mats):
        super().walls(tris, mats)
        self.tris = tris

    def facade(self, f, F):
        for it in f.get("items", []):
            if it["t"] == "win" and not self.under_eaves(F, it):
                print("scuole_paladina_agno: %s window at u %.1f z %.1f over the wall top, left out"
                      % (self.s["id"], it["u"], it["z"]), flush=True)
                continue
            G = F
            if it.get("lift"):
                G = pc.Facade(F.a + F.n * it["lift"], F.b + F.n * it["lift"], F.z0, F.n, F.prof)
            getattr(self, "i_" + it["t"])(G, it)

    def under_eaves(self, F, it, clear=0.7):
        """A spec window (with its shutters) stands on a wall of this facade's plane and keeps clear under its top:
        where a house steps down to a lower roof, a row placed along the whole facade hung over the eaves (Paladina)."""
        if not getattr(self, "tris", None):
            return True
        if getattr(self, "_planes", None) is None:
            self._planes = wall_planes(self.tris)
        w = it.get("w", 1.1) + 0.6
        for cu in (it["u"] - w / 2, it["u"] + w / 2):
            P = np.asarray(F.P(cu, it["z"] + it.get("h", 1.4) + clear, 0), float)
            ok = False
            for pl in self._planes:
                if pl["n"] @ np.asarray(F.n[:2], float) < 0.98 or abs(P[:2] @ pl["n"] - pl["off"]) > 0.8:
                    continue
                if _inside(pl["uz"], (float(P[:2] @ pl["t"]), float(P[2]))):
                    ok = True
                    break
            if not ok:
                return False
        return True

    # ---------------- items
    def i_rustic(self, F, it):
        """Grey stone slabs from u0 to u1, z0 to z1, d out of the wall, with sunk joints every "course" m."""
        u0, u1, z0, z1, d = it["u0"], it["u1"], it.get("z0", 0.0), it["z1"], it.get("d", 0.08)
        c = pc.col(it.get("col", (196, 194, 186)))
        self.m.box3("mp_pura_plaster", F.P(u0, z0, 0), F.ex(u1 - u0), F.ey(d), [0, 0, z1 - z0],
                    dr.tint(c, pc.PLASTER_MEAN), skip=("-y",))
        jc = tuple(int(v * 0.62) for v in c)
        z = z0 + it.get("course", 0.5)
        while z < z1 - 0.1:
            self.d.box3("mp_pura_metal", F.P(u0, z - 0.012, d), F.ex(u1 - u0), F.ey(0.004), [0, 0, 0.024], jc,
                        skip=("-y",))
            z += it.get("course", 0.5)

    def i_veranda(self, F, it):
        """A glazed veranda u0..u1, d deep, h high on a low plinth, a flat roof and a striped awning on its front."""
        u0, u1, d, h = it["u0"], it["u1"], it.get("d", 2.4), it.get("h", 2.8)
        z = it.get("z", 0.0)
        fr = pc.col(it.get("frame", "white"))
        self.m.box3("mp_pura_plaster", F.P(u0, z, 0), F.ex(u1 - u0), F.ey(d), [0, 0, 0.5],
                    dr.tint(pc.col(it.get("base", "beige")), pc.PLASTER_MEAN), skip=("-y",))
        self.m.box3("mp_pura_plaster", F.P(u0, z + h, 0), F.ex(u1 - u0), F.ey(d + 0.15), [0, 0, 0.22],
                    dr.tint(fr, pc.PLASTER_MEAN), skip=("-y",))
        n3 = F.N3()
        t3 = np.array([F.t[0], F.t[1], 0.0])
        # glass: front and two ends, both faces
        for a, e, nn in ((F.P(u0, z + 0.5, d), F.ex(u1 - u0), n3), (F.P(u0, z + 0.5, 0), F.ey(d), -t3),
                         (F.P(u1, z + 0.5, d), F.ey(-d), t3)):
            L = float(np.linalg.norm(e))
            q = [a, a + e, a + e + [0, 0, h - 0.5], a + [0, 0, h - 0.5]]
            self.d.wq("mp_pura_glass", q, nn, [(0, 0), (L, 0), (L, 1), (0, 1)], (255, 255, 255))
            self.d.wq("mp_pura_glass", q[::-1], -nn, [(0, 1), (L, 1), (L, 0), (0, 0)], (255, 255, 255))
            k = max(1, int(round(L / 1.3)))
            et = e / L
            for i in range(k + 1):
                p = a + et * (L * i / k)
                self.d.box3("mp_pura_metal", p - et * 0.04 - [*(F.n * 0.03), 0], et * 0.08, [*(F.n * 0.06), 0],
                            [0, 0, h - 0.5], fr)
            self.d.box3("mp_pura_metal", a - [*(F.n * 0.03), 0] + [0, 0, 1.0], e, [*(F.n * 0.06), 0], [0, 0, 0.05], fr)
        if it.get("c1"):
            self.i_awning(pc.Facade(F.a + F.n * d, F.b + F.n * d, F.z0, F.n, ()),
                          {"u0": u0, "u1": u1, "z": z + h - 0.05, "d": it.get("ad", 1.2), "drop": 0.4,
                           "c1": it["c1"], "c2": it.get("c2", "white")})

    def i_ribbon(self, F, it):
        """A band of windows u0..u1 at z, h high, mullions every "mull" m, dark frames, an outside blind ("down")."""
        u0, u1, z, h = it["u0"], it["u1"], it["z"], it.get("h", 1.6)
        mull = it.get("mull", 1.4)
        k = max(1, int(round((u1 - u0) / mull)))
        fr = pc.col(it.get("frame", "dkgrey"))
        down = it.get("down", 0.0)
        bc = pc.col(it.get("blind", (200, 120, 60)))
        for i in range(k):
            a, b = u0 + (u1 - u0) * i / k, u0 + (u1 - u0) * (i + 1) / k
            o = F.P(a, z, 0.012)
            self.d.wq("mp_pura_atlas", [o, o + F.ex(b - a), o + F.ex(b - a) + [0, 0, h], o + [0, 0, h]], F.N3(),
                      self.A.uv("window_plain"), (255, 255, 255))
            dd = down[i % len(down)] if isinstance(down, list) else down
            if dd > 0:
                o = F.P(a, z + h * (1 - dd), 0.03)
                self.d.wq("mp_pura_atlas", [o, o + F.ex(b - a), o + F.ex(b - a) + [0, 0, h * dd], o + [0, 0, h * dd]],
                          F.N3(), self.A.uv("roller"), bc)
        for i in range(k + 1):
            a = u0 + (u1 - u0) * i / k
            self.d.box3("mp_pura_metal", F.P(a - 0.04, z, 0), F.ex(0.08), F.ey(0.06), [0, 0, h], fr, skip=("-y",))
        for zz in (z - 0.06, z + h):
            self.d.box3("mp_pura_metal", F.P(u0 - 0.04, zz, 0), F.ex(u1 - u0 + 0.08), F.ey(0.08 if zz < z else 0.06),
                        [0, 0, 0.06], fr, skip=("-y",))

    # ---------------- windows on the walls the spec does not dress
    def auto(self):
        a = self.s.get("auto")
        if not a or not getattr(self, "tris", None):
            return 0
        lines = []
        for f in self.s.get("facades", []):
            if f.get("keep_auto"):           # a facade with a few items only (a sign, a veranda): windows still laid
                continue
            p, q = np.asarray(f["a"], float), np.asarray(f["b"], float)
            lines.append((p, q))
        style = a.get("style", "shutter")
        storey, first, w, h = a.get("storey", 3.0), a.get("first", 1.0), a.get("w", 1.1), a.get("h", 1.4)
        step = a.get("step", 2.8)
        zmax = a.get("floors", 9)
        n_items = 0
        for pl in wall_planes(self.tris):
            n, t = pl["n"], pl["t"]
            if pl["u1"] - pl["u0"] < a.get("min_len", 2.6):
                continue
            # a wall a spec facade dresses already
            mid = t * (pl["u0"] + pl["u1"]) / 2 + n * pl["off"]
            if any(abs((mid - p) @ np.array([-(q - p)[1], (q - p)[0]]) / np.linalg.norm(q - p)) < 1.0 and
                   abs(n @ ((q - p) / np.linalg.norm(q - p))) < 0.2 and
                   -1.0 < (mid - p) @ (q - p) / np.linalg.norm(q - p) < np.linalg.norm(q - p) + 1.0 for p, q in lines):
                continue
            # the ground in front of the wall (the walls stand sunk into it)
            zfoot = min(float(q[:, 1].min()) for q in pl["uz"])
            us = np.linspace(pl["u0"] + 0.5, pl["u1"] - 0.5, 5)
            gs = [self.g(*(t * u + n * (pl["off"] + 1.5))) for u in us]
            z0 = max(zfoot, float(np.median(gs)))
            a2 = t * pl["u0"] + n * pl["off"]
            b2 = t * pl["u1"] + n * pl["off"]
            F = pc.Facade(a2, b2, z0, n)
            L = F.L
            ztop = max(float(q[:, 1].max()) for q in pl["uz"]) - z0
            for fl in range(zmax):
                zw = first + fl * storey
                if a.get("from_top") is not None:      # rows down from the wall top (a storey set back on a podium)
                    zw = ztop - a["from_top"] - h - fl * storey
                    if zw < 0.8:
                        break
                if fl == 0 and a.get("skip_ground"):
                    continue
                if style == "ribbon":
                    # the longest run of the band that fits under the wall top
                    good = [u for u in np.arange(0.6, L - 0.6 + 1e-6, 0.35)
                            if all(_inside(pl["uz"], (pl["u0"] + u, z0 + zz)) for zz in (zw - 0.1, zw + h + 0.35))]
                    if len(good) < 3:
                        continue
                    runs, cur = [], [good[0]]
                    for u in good[1:]:
                        if u - cur[-1] < 0.4:
                            cur.append(u)
                        else:
                            runs.append(cur)
                            cur = [u]
                    runs.append(cur)
                    for r in runs:
                        if r[-1] - r[0] < 1.4:
                            continue
                        rng = (abs(hash((round(pl["off"], 1), fl))) % 100) / 100
                        self.i_ribbon(F, {"u0": r[0], "u1": r[-1], "z": zw, "h": h, "mull": a.get("mull", 1.35),
                                          "down": [0.0, 0.6 * rng, 0.0, 0.9 * rng, 0.3][fl % 5:] + [0.0, 0.5, 0.0],
                                          "blind": a.get("blind", (204, 120, 56)), "frame": a.get("frame", "dkgrey")})
                        n_items += 1
                    continue
                k = int((L - 1.2) // step)
                if k < 1:
                    continue
                pad = (L - (k - 1) * step) / 2
                for i in range(k):
                    u = pad + i * step
                    # the top row keeps EAVE_CLEAR under the wall top: the eaves hang lower than the wall's
                    # top edge and a window up to it read as cut by the roof (Farmacia corner, Paladina, michi)
                    top = h + a.get("eave", EAVE_CLEAR)
                    corners = [(u - w / 2 - 0.4, zw - 0.15), (u + w / 2 + 0.4, zw - 0.15), (u - w / 2 - 0.4, zw + top),
                               (u + w / 2 + 0.4, zw + top)]
                    if not all(_inside(pl["uz"], (pl["u0"] + cu, z0 + cz)) for cu, cz in corners):
                        continue
                    it = {"u": u, "z": zw, "w": w, "h": h}
                    if style == "roll":
                        it.update(kind="roll", down=[0.2, 0.5, 0.0, 0.8][(i + fl) % 4], sh=pc.col(a.get("sh", "white")),
                                  sill=True)
                    else:
                        it.update(sh=pc.col(a.get("sh", "green")), state=["open", "open", "closed", "half"][(i * 3 + fl) % 4])
                    self.i_win(F, it)
                    n_items += 1
        return n_items

    # ---------------- free-standing
    def extras(self):
        self.auto()
        super().extras()
        for it in self.s.get("extras", []):
            getattr(self, "x_" + it["t"], lambda it: None)(it)

    def _rect(self, it):
        c = np.asarray(it["c"], float)
        ang = math.radians(it.get("ang", 0.0))
        t = np.array([math.cos(ang), math.sin(ang)])
        n = np.array([-t[1], t[0]])
        return c, t, n

    def x_panels(self, it):
        """Rows of solar panels on a flat roof: centre c, rows along ang, "len" m long, "rows" rows of "w" m (tilted)."""
        c, t, n = self._rect(it)
        z, L, w, rows, gap = it["z"], it["len"], it.get("w", 1.7), it.get("rows", 3), it.get("gap", 0.8)
        tilt = math.radians(it.get("tilt", 12))
        uv = self.A.uv("solar")
        for r in range(rows):
            off = (r - (rows - 1) / 2) * (w * math.cos(tilt) + gap)
            o = c + n * (off - w * math.cos(tilt) / 2) - t * L / 2
            p0 = np.array([*o, z])
            e = np.array([*(t * L), 0.0])
            up = np.array([*(n * w * math.cos(tilt)), w * math.sin(tilt)])
            q = [p0, p0 + e, p0 + e + up, p0 + up]
            nn = np.cross(e, up)
            nn /= np.linalg.norm(nn)
            k = max(1, int(round(L / 2.0)))
            for i in range(k):
                qa = [p0 + e * i / k, p0 + e * (i + 1) / k, p0 + e * (i + 1) / k + up, p0 + e * i / k + up]
                self.d.wq("mp_pura_atlas", qa, nn, uv, (255, 255, 255))
            self.d.wq("mp_pura_metal", q[::-1], -nn, [(0, 0), (1, 0), (1, 1), (0, 1)], (60, 62, 66))   # underside

    def x_umbrella(self, it):
        x, y = it["c"]
        z = it.get("z") or self.g(x, y)
        r, hh = it.get("r", 1.4), it.get("h", 2.3)
        c = pc.col(it.get("col", "white"))
        self.d.tube("mp_pura_metal", [np.array([x, y, z]), np.array([x, y, z + hh + 0.15])], 0.025, pc.col("alu"), k=6)
        k = 8
        top = np.array([x, y, z + hh + 0.15])
        for i in range(k):
            a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
            p = np.array([x + r * math.cos(a0), y + r * math.sin(a0), z + hh - 0.25])
            q = np.array([x + r * math.cos(a1), y + r * math.sin(a1), z + hh - 0.25])
            nn = np.cross(p - top, q - top)
            nn /= np.linalg.norm(nn)
            self.d.tri("mp_pura_metal", [top, p, q], nn, [(0, 0), (1, 0), (1, 1)], c)
            self.d.tri("mp_pura_metal", [top, q, p], -nn, [(0, 0), (1, 0), (1, 1)], tuple(int(v * 0.8) for v in c))

    def x_table(self, it):
        x, y = it["c"]
        z = it.get("z") or self.g(x, y)
        c = pc.col(it.get("col", "white"))
        self.d.tube("mp_pura_metal", [np.array([x, y, z]), np.array([x, y, z + 0.72])], 0.03, pc.col("dkgrey"), k=6)
        self.d.box3("mp_pura_metal", [x - 0.4, y - 0.4, z + 0.72], [0.8, 0, 0], [0, 0.8, 0], [0, 0, 0.03], c)
        for k in range(it.get("chairs", 2)):
            a = math.pi * k + 0.3
            cx, cy = x + 0.75 * math.cos(a), y + 0.75 * math.sin(a)
            self.d.box3("mp_pura_metal", [cx - 0.22, cy - 0.22, z + 0.42], [0.44, 0, 0], [0, 0.44, 0], [0, 0, 0.04], c)
            self.d.tube("mp_pura_metal", [np.array([cx, cy, z]), np.array([cx, cy, z + 0.42])], 0.02, pc.col("dkgrey"), k=5)

    def x_court(self, it):
        """A bocce court: sand within low boards, "len" x "w" round c, along ang, at z."""
        c, t, n = self._rect(it)
        L, w, z = it["len"], it.get("w", 4.0), it["z"]
        P = [c - t * L / 2 - n * w / 2, c + t * L / 2 - n * w / 2, c + t * L / 2 + n * w / 2, c - t * L / 2 + n * w / 2]
        P3 = [np.array([*p, z + 0.04]) for p in P]
        self.m.wq("mp_pura_atlas", P3, [0, 0, 1], self.A.uv("bocce"), (255, 255, 255))
        for p, q in zip(P, P[1:] + P[:1]):
            e = q - p
            L2 = np.linalg.norm(e)
            nn = np.array([-e[1], e[0]]) / L2
            self.m.box3("mp_pura_plaster", [*(p - nn * 0.08), z - 0.3], [*e, 0], [*(nn * 0.16), 0], [0, 0, 0.6],
                        dr.tint(pc.col("concrete"), pc.PLASTER_MEAN))


SITES = (("spa_agno", ("agno_farmacia", "agno_soldate", "agno_centrali")), ("spa_paladina", ("paladina",)),
         ("spa_scuole", ("scuole_caslano",)))


def scuole_paladina_agno_step(root, report=None, only=None):
    """One shape (and one decor shape) per site: a single shape over Agno, Pura and Caslano (2.5 km) had its origin
    in the fields between them and render3d culled it (and the game would draw it from everywhere)."""
    for name, ids in SITES:
        ids = [i for i in ids if not only or i in only]
        if ids:
            pc.pura_cantonale_step(root, report and report.replace(".json", f"_{name}.json"), ids, spec_path=SPEC,
                                   group=GROUP, name=name, prefix="spa", house_cls=House, pictures=_pictures)
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(scuole_paladina_agno_step(sys.argv[1], only=sys.argv[2].split(",") if len(sys.argv) > 2 else None))
