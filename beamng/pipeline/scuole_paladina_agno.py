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
import bng
from area import here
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
    # red brick (a 1 x 1 m tile: 13 courses of 7.7 cm, 25 cm bricks, light mortar), Agno's brick block
    im = Image.new("RGB", (512, 512), (214, 204, 190))
    d = ImageDraw.Draw(im)
    ch = 512 / 13
    for r in range(13):
        y0 = int(r * ch)
        off = 64 if r % 2 else 0
        for x in range(-128 + off, 512, 128):
            c = np.clip(rng.normal(0, 10, 3) + (176, 82, 56), 0, 255).astype(int)
            d.rectangle([x + 3, y0 + 3, x + 124, int(y0 + ch) - 3], fill=tuple(int(v) for v in c))
    a = np.asarray(im, np.int16) + rng.normal(0, 7, (512, 512, 1)).astype(np.int16)
    A.put("brick", Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB"))
    # the hair salon's black box sign (parody of the real name)
    im = Image.new("RGB", (1200, 200), (22, 22, 24))
    d = ImageDraw.Draw(im)
    d.text((600, 82), "DYNAMEC LOOK", font=dr._font(pc.INTER_SB, 104), fill=(236, 236, 236), anchor="mm")
    d.text((600, 165), "HAIR  ·  BEAUTY", font=dr._font(pc.INTER_SB, 40), fill=(190, 160, 110), anchor="mm")
    A.put("dynamec", im)
    # Swiss direction sign: blue main-road arrow board to the left, the motorway pictogram in green (places are real)
    im = Image.new("RGB", (600, 300), (24, 82, 170))
    d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 595, 295], outline=(240, 240, 240), width=8)
    d.polygon([(20, 150), (80, 60), (80, 240)], fill=(240, 240, 240))
    f = dr._font(pc.INTER_B, 76)
    d.text((110, 100), "Bioggio", font=f, fill=(240, 240, 240), anchor="lm")
    d.text((110, 215), "Lugano", font=f, fill=(240, 240, 240), anchor="lm")
    d.rounded_rectangle([440, 170, 575, 262], 12, fill=(20, 130, 70))
    d.text((507, 216), "A2", font=dr._font(pc.INTER_B, 58), fill=(240, 240, 240), anchor="mm")
    A.put("dir_agno", im)
    # flags: Switzerland, Ticino (red over blue)
    im = Image.new("RGB", (240, 240), (214, 30, 36))
    d = ImageDraw.Draw(im)
    d.rectangle([100, 40, 140, 200], fill=(255, 255, 255))
    d.rectangle([40, 100, 200, 140], fill=(255, 255, 255))
    A.put("flag_ch", im)
    im = Image.new("RGB", (160, 240), (214, 30, 36))
    ImageDraw.Draw(im).rectangle([0, 120, 159, 239], fill=(24, 70, 160))
    A.put("flag_ti", im)
    # the village map board (green frame, pale map, a legend)
    im = Image.new("RGB", (480, 300), (238, 234, 220))
    d = ImageDraw.Draw(im)
    for k in range(60):
        x0, y0 = rng.integers(10, 300), rng.integers(40, 280)
        d.rectangle([x0, y0, x0 + rng.integers(8, 30), y0 + rng.integers(6, 20)], fill=(214, 190, 170))
    d.line([(10, 160), (300, 120), (330, 290)], fill=(250, 220, 120), width=9)
    d.rectangle([0, 0, 479, 34], fill=(40, 96, 60))
    d.text((240, 17), "AGNO", font=dr._font(pc.INTER_B, 26), fill=(240, 240, 240), anchor="mm")
    for k in range(9):
        d.line([(320, 60 + 24 * k), (460, 60 + 24 * k)], fill=(90, 90, 90), width=5)
    A.put("mapboard", im)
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

    def i_brick(self, F, it):
        """Red brick infill u0..u1, z0..z1 (1 m tiles of the brick cell), 1 cm out of the plaster."""
        u0, u1, z0, z1 = it["u0"], it["u1"], it["z0"], it["z1"]
        (a0, b0), (a1, _), (_, b1) = self.A.uv("brick")[:3]
        u = u0
        while u < u1 - 1e-6:
            du = min(1.0, u1 - u)
            z = z0
            while z < z1 - 1e-6:
                dz = min(1.0, z1 - z)
                o = F.P(u, z, it.get("off", 0.012))
                uv = [(a0, b0), (a0 + (a1 - a0) * du, b0), (a0 + (a1 - a0) * du, b0 + (b1 - b0) * dz),
                      (a0, b0 + (b1 - b0) * dz)]
                self.d.wq("mp_pura_atlas", [o, o + F.ex(du), o + F.ex(du) + [0, 0, dz], o + [0, 0, dz]], F.N3(), uv,
                          (255, 255, 255))
                z += dz
            u += du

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

    # ---------------- street furniture and road paint (Agno junction, michi's photo)
    def _z(self, x, y):
        """The top of the paved surface (road, yard, pavement) at x, y, else the terrain."""
        z = road_top(x, y)
        return self.g(x, y) if z is None else z

    def x_hedge(self, it):
        """A clipped hedge along the polyline pts, w wide and h high."""
        P = [np.asarray(q, float) for q in it["pts"]]
        w, h = it.get("w", 0.7), it.get("h", 0.8)
        c = dr.tint(pc.col(it.get("col", (64, 96, 48))), pc.PLASTER_MEAN)
        for p, q in zip(P, P[1:]):
            e = q - p
            n = np.array([-e[1], e[0]]) / np.linalg.norm(e)
            z = min(self._z(*p), self._z(*q))
            self.m.box3("mp_pura_plaster", [*(p - n * w / 2), z - 0.1], [*e, 0], [*(n * w), 0], [0, 0, h + 0.1], c)

    def x_pillar(self, it):
        """A gate pillar of grey stone (s square, h high) with a cap and a stone ball."""
        x, y = it["c"]
        z = self._z(x, y)
        s, h = it.get("s", 0.55), it.get("h", 2.1)
        c = dr.tint(pc.col((198, 194, 184)), pc.PLASTER_MEAN)
        self.m.box3("mp_pura_plaster", [x - s / 2, y - s / 2, z - 0.1], [s, 0, 0], [0, s, 0], [0, 0, h + 0.1], c)
        self.m.box3("mp_pura_plaster", [x - s / 2 - 0.06, y - s / 2 - 0.06, z + h], [s + 0.12, 0, 0], [0, s + 0.12, 0],
                    [0, 0, 0.12], c)
        r, k = s * 0.38, 8
        zc = z + h + 0.12 + r
        for i in range(k):
            for j in range(k // 2):
                pts = []
                for (ii, jj) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    a, b = 2 * math.pi * ii / k, math.pi * jj / (k // 2) - math.pi / 2
                    pts.append(np.array([x + r * math.cos(a) * math.cos(b), y + r * math.sin(a) * math.cos(b),
                                         zc + r * math.sin(b)]))
                nn = (sum(pts) / 4) - np.array([x, y, zc])
                self.d.wq("mp_pura_plaster", pts, nn / np.linalg.norm(nn), [(0, 0), (1, 0), (1, 1), (0, 1)], c)

    def x_railing(self, it):
        """A low wall (0.5 m) with an iron bar railing on top along pts."""
        P = [np.asarray(q, float) for q in it["pts"]]
        wc = dr.tint(pc.col((198, 194, 184)), pc.PLASTER_MEAN)
        for p, q in zip(P, P[1:]):
            e = q - p
            L = np.linalg.norm(e)
            n = np.array([-e[1], e[0]]) / L
            z = min(self._z(*p), self._z(*q))
            self.m.box3("mp_pura_plaster", [*(p - n * 0.15), z - 0.1], [*e, 0], [*(n * 0.3), 0], [0, 0, 0.6], wc)
            k = int(L / 0.14)
            for i in range(k + 1):
                b = np.array([*(p + e * i / max(1, k)), z + 0.5])
                self.d.box3("mp_pura_metal", b - [0.01, 0.01, 0], [0.02, 0, 0], [0, 0.02, 0], [0, 0, it.get("h", 1.2)],
                            pc.col("black"), skip=("-z", "+z"))
            for zz in (0.55, it.get("h", 1.2) + 0.45):
                self.d.box3("mp_pura_metal", [*(p - n * 0.02), z + zz], [*e, 0], [*(n * 0.04), 0], [0, 0, 0.04],
                            pc.col("black"))

    def x_pole(self, it):
        """A grey pole with a picture (sign, board) on it facing "face" (deg, compass bearing of the reader's view
        towards it), or a flagpole ("flag": the cell hangs from the top)."""
        x, y = it["c"]
        z = self._z(x, y)
        h = it.get("h", 3.0)
        self.d.tube("mp_pura_metal", [np.array([x, y, z - 0.1]), np.array([x, y, z + h])], it.get("r", 0.04),
                    pc.col(it.get("col", "alu")), k=8)
        if "cell" not in it:
            return
        b = math.radians(it["face"])
        dv = np.array([math.sin(b), math.cos(b)])          # the reader looks along dv: the picture faces -dv
        t = np.array([dv[1], -dv[0]])                       # the reader's right
        w, ph = it["w"], it["ph"]
        zt = z + h - (0.05 if it.get("flag") else it.get("drop", 0.0)) - ph
        o = np.array([x, y]) - dv * 0.05 - t * (0.0 if it.get("flag") else w / 2)
        q = [np.array([*o, zt]), np.array([*(o + t * w), zt]), np.array([*(o + t * w), zt + ph]), np.array([*o, zt + ph])]
        nn = np.array([*-dv, 0.0])
        self.d.wq("mp_pura_atlas", q, nn, self.A.uv(it["cell"]), (255, 255, 255))
        back = self.A.uv(it["cell"], flip=True) if it.get("flag") else [(0, 0), (1, 0), (1, 1), (0, 1)]
        self.d.wq("mp_pura_atlas" if it.get("flag") else "mp_pura_metal", q[::-1], -nn,
                  back[::-1] if it.get("flag") else back, (255, 255, 255) if it.get("flag") else pc.col("alu"))

    def x_bollard(self, it):
        for x, y in it["pts"]:
            z = self._z(x, y)
            self.d.tube("mp_pura_metal", [np.array([x, y, z - 0.05]), np.array([x, y, z + 0.9])], 0.05,
                        pc.col((40, 40, 42)), k=8)
            self.d.tube("mp_pura_metal", [np.array([x, y, z + 0.7]), np.array([x, y, z + 0.85])], 0.055,
                        pc.col((230, 190, 30)), k=8)

    # road paint: mp_road_paint of the level, 2 cm over the asphalt (markings_net.LIFT)
    def _paint(self, P2, color="white"):
        mat = "mp_road_paint" if color == "white" else "mp_road_paint_yellow"
        P = [np.array([x, y, self._z(x, y) + 0.025]) for x, y in P2]
        if len(P) == 3:
            self.d.tri(mat, P, [0, 0, 1], [(0, 0), (1, 0), (1, 1)], (255, 255, 255))
        else:
            self.d.wq(mat, P, [0, 0, 1], [(0, 0), (1, 0), (1, 1), (0, 1)], (255, 255, 255))

    def x_line(self, it):
        """A painted line along pts, w wide; "dash": [on, off] m."""
        P = [np.asarray(q, float) for q in it["pts"]]
        w = it.get("w", 0.15)
        on, off = it.get("dash", (None, None))
        for p, q in zip(P, P[1:]):
            e = q - p
            L = np.linalg.norm(e)
            t, n = e / L, np.array([-e[1], e[0]]) / L * w / 2
            segs = [(0.0, L)] if not on else [(a, min(L, a + on)) for a in np.arange(0, L, on + off)]
            for a, b in segs:
                # long lines in 2 m pieces (they follow the road's height)
                k = max(1, int(math.ceil((b - a) / 2.0)))
                for i in range(k):
                    s0, s1 = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
                    c0, c1 = p + t * s0, p + t * s1
                    self._paint([c0 - n, c1 - n, c1 + n, c0 + n], it.get("color", "white"))

    def x_teeth(self, it):
        """Give-way triangles from a to b, tips towards "tip" side (+1 left of a->b, -1 right)."""
        a, b = np.asarray(it["a"], float), np.asarray(it["b"], float)
        e = b - a
        L = np.linalg.norm(e)
        t, n = e / L, np.array([-e[1], e[0]]) / L * it.get("tip", 1)
        base, ln, step = it.get("base", 0.5), it.get("len", 0.6), it.get("step", 1.0)
        for s0 in np.arange(0.2, L - base + 1e-6, step):
            p = a + t * s0
            self._paint([p, p + t * base, p + t * base / 2 + n * ln])

    def x_arrow(self, it):
        """A lane arrow at c pointing along "ang" (compass deg): kind straight, right, left, straight_left."""
        c = np.asarray(it["c"], float)
        b = math.radians(it["ang"])
        f = np.array([math.sin(b), math.cos(b)])
        r = np.array([f[1], -f[0]])
        L = it.get("len", 5.0)
        sw, hw, hl = 0.15, 0.6, 1.4

        def P(u, v):                                       # u along the arrow from its tail, v to the right
            return c + f * (u - L / 2) + r * v
        kind = it["kind"]
        if kind in ("straight", "straight_left"):
            self._paint([P(0, -sw), P(0, sw), P(L - hl, sw), P(L - hl, -sw)])
            self._paint([P(L - hl, -hw), P(L - hl, hw), P(L, 0)])
        if kind in ("right", "left", "straight_left"):
            sg = 1 if kind == "right" else -1
            u0 = 0 if kind != "straight_left" else L * 0.35
            stem = L * 0.45 if kind != "straight_left" else L * 0.2
            if kind != "straight_left":
                self._paint([P(0, -sw), P(0, sw), P(u0 + stem, sw), P(u0 + stem, -sw)])
            # the bent part: from the stem out to the side, then the head
            a0, a1 = P(u0 + stem, 0), P(u0 + stem + 1.2, sg * 1.0)
            d = a1 - a0
            d /= np.linalg.norm(d)
            nn = np.array([-d[1], d[0]]) * sw
            self._paint([a0 - nn, a1 - nn, a1 + nn, a0 + nn])
            tip = a1 + d * 1.2
            self._paint([a1 - np.array([-d[1], d[0]]) * hw, tip, a1 + np.array([-d[1], d[0]]) * hw][::sg])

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


_ROADS = []


def road_top(x, y):
    """The highest paved top face (roads, yards, pavements) over x, y, or None (set by load_road_tops)."""
    if not _ROADS:
        return None
    P, T = _ROADS
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    l1 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d
    l2 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d
    l3 = 1 - l1 - l2
    k = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
    if not k.any():
        return None
    z = l1[k] * a[k, 2] + l2[k] * b[k, 2] + l3[k] * c[k, 2]
    return float(z.max())


def load_road_tops(root, box):
    """The up faces of the road, yard and pavement shapes inside box (x0, y0, x1, y1), first geometry only."""
    import json, re
    lv = os.path.join(root, "levels", pc.LEVEL_NAME)
    tris = []
    for dp, _, fs in os.walk(os.path.join(lv, "main", "MissionGroup", "roads")):
        if "items.level.json" not in fs:
            continue
        for l in open(os.path.join(dp, "items.level.json")):
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "")
            if not any(k in sn for k in ("/road_m3", "/road_", "/sidewalks", "/surfaces")) or "wear" in sn:
                continue
            fp = os.path.join(root, sn.lstrip("/"))
            if not fp.endswith(".dae") or not os.path.exists(fp):
                continue
            s = open(fp).read()
            i = s.find("</geometry>")
            s = s[:i] if i > 0 else s
            m = re.search(r'-pa"[^>]*>([^<]*)<', s)
            if not m:
                continue
            V = np.fromstring(m.group(1), float, sep=" ").reshape(-1, 3) + np.array(o.get("position", [0, 0, 0]))
            if not ((V[:, 0] > box[0]) & (V[:, 0] < box[2]) & (V[:, 1] > box[1]) & (V[:, 1] < box[3])).any():
                continue
            for t in re.finditer(r'<triangles material="([^"]*)" count="\d+">(.*?)<p>([^<]*)</p>', s, re.S):
                if "wall" in t.group(1) or "skirt" in t.group(1):
                    continue
                st = len(re.findall(r"<input ", t.group(2)))
                T = V[np.fromstring(t.group(3), int, sep=" ").reshape(-1, 3, st)[:, :, 0]]
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                A = np.linalg.norm(n, axis=1) + 1e-12
                C = T.mean(1)
                k = (np.abs(n[:, 2]) / A > 0.7) & (C[:, 0] > box[0]) & (C[:, 0] < box[2]) & (C[:, 1] > box[1]) & \
                    (C[:, 1] < box[3])
                tris.append(T[k])
    _ROADS[:] = [None, np.concatenate(tris)] if tris else []


# the old rule-made paint (markings_net) where the hand-laid paint of michi's photo replaces it: the dashed centre
# line of the rules ran up the middle of the two lanes into the junction
UNPAINT = {"spa_agno": [[(2333.6, 611.0), (2346.2, 611.0), (2347.4, 634.0), (2334.0, 634.5)]]}


def unpaint(root, polys):
    import json, re, time, zipfile
    import shapely
    zi = bng.LevelFiles(root)
    lv = f"levels/{pc.LEVEL_NAME}"
    P = shapely.union_all([shapely.Polygon(q) for q in polys])
    items = f"{lv}/main/MissionGroup/roads/markings/items.level.json"
    if items not in zi.NameToInfo:
        return 0
    new, n = {}, 0
    for l in zi.read(items).decode("utf-8").splitlines():
        if not l.strip():
            continue
        o = json.loads(l)
        sn = o.get("shapeName", "").lstrip("/")
        if sn not in zi.NameToInfo or not sn.endswith(".dae"):
            continue
        s = zi.read(sn).decode("utf-8")
        out, last, k = [], 0, 0
        for gm, V in pc._geoms(s, np.asarray(o.get("position", [0, 0, 0]), float)):
            G = gm.group(0)
            parts, lg = [], 0
            for b in re.finditer(r'<triangles material="([^"]+)" count="(\d+)">(.*?)<p>([^<]*)</p>\s*</triangles>', G, re.S):
                st = len(re.findall(r"<input ", b.group(3)))
                idx = np.fromstring(b.group(4), np.int64, sep=" ").reshape(-1, 3, st)
                C = V[idx[:, :, 0]].mean(1)
                kill = shapely.contains_xy(P, C[:, 0], C[:, 1])
                parts.append(G[lg:b.start()])
                if kill.any():
                    k += int(kill.sum())
                    keep = idx[~kill]
                    if len(keep):
                        parts.append('<triangles material="%s" count="%d">%s<p>%s</p></triangles>'
                                     % (b.group(1), len(keep), b.group(3), " ".join(map(str, keep.ravel()))))
                else:
                    parts.append(b.group(0))
                lg = b.end()
            parts.append(G[lg:])
            out.append(s[last:gm.start()])
            out.append("".join(parts))
            last = gm.end()
        out.append(s[last:])
        if k:
            new[sn] = "".join(out).encode("utf-8")
            n += k
    if not new:
        return 0
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in new:
                zo.writestr(inf, new.pop(inf.filename))
            else:
                zo.keep(inf)
    print("scuole_paladina_agno: %d old paint triangles removed under the hand-laid paint" % n, flush=True)
    return n


SITES = (("spa_agno", ("agno_farmacia", "agno_soldate", "agno_centrali", "agno_mattoni", "agno_salmone", "agno_rosa",
                       "agno_crema", "agno_gialla")),
         ("spa_paladina", ("paladina",)), ("spa_scuole", ("scuole_caslano",)))


# about where each site is: a Ticino zone builds its own (area.here)
WHERE = {"spa_agno": (2331, 627), "spa_paladina": (211, -826), "spa_scuole": (712, -1625)}


def scuole_paladina_agno_step(root, report=None, only=None):
    """One shape (and one decor shape) per site: a single shape over Agno, Pura and Caslano (2.5 km) had its origin
    in the fields between them and render3d culled it (and the game would draw it from everywhere)."""
    for name, ids in SITES:
        ids = [i for i in ids if not only or i in only]
        if ids and here(*WHERE[name]):
            if name in UNPAINT:
                unpaint(root, UNPAINT[name])
            if name == "spa_agno":
                load_road_tops(root, (2290, 590, 2400, 700))
            else:
                _ROADS[:] = []
            pc.pura_cantonale_step(root, report and report.replace(".json", f"_{name}.json"), ids, spec_path=SPEC,
                                   group=GROUP, name=name, prefix="spa", house_cls=House, pictures=_pictures)
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(scuole_paladina_agno_step(sys.argv[1], only=sys.argv[2].split(",") if len(sys.argv) > 2 else None))
