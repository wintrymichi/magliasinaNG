"""Every petrol station of the map modelled by hand (v3.4, 2026-12-20, michi: "modella manualmente tutti i benzinai").

Eight stations were already by hand before this step: the AVIA, Eni and ANFRA of Magliaso (distributori_magliaso),
the Coop Pronto (negozi_magliaso), Piccadilly and Quickservice at Caslano (caslano_giro2), the SOCAR of Bioggio
(bioggio) and the Garage Bivio at Curio (curio_bedigliora). The rest of the area (OpenStreetMap amenity=fuel inside
area.polygon, plus the two of Caslano that OSM tags only as their shop) still had the survey's canopies as bare
slabs on roof_posts' posts over empty forecourts. This step builds them:

- Eni at Tresa (Monteggio, OSM n4934580331): two small canopies side by side on the road to Ponte Cremenaga;
- Eni at Manno (n400879398): the big canopy south of the shop, four islands (photos 2016, Mapillary);
- Migrol + migrolino at Manno (n9032304502): the long canopy on the road to Lamone, three rows of islands (2021);
- SOCAR at Caslano, Via Colombera 24 (canopy only in the survey; its shop "Mio" is the house beside it, OSM w173468028);
- IP / Euro Service at Caslano, Via Cantonale 36 (shop OSM w390335780).

The pump at the boat yard south of Caslano (n3036859522) is a boat pump on the jetty: no car reaches it, left out.

What is drawn here and what comes from the game (michi 2026-12-20: the game's own assets wherever they exist): the
pump islands, dispensers, payment terminals, fire extinguishers and small price boards are Italy's petrol station kit
(/levels/italy/art/shapes/buildings/italy_petrolstation_*, placed as TSStatics the way Italy's own prefabs place
them: dispensers 0.2 m up on the concrete base, their x along the island). Only what carries a name is drawn here:
the canopy's fascia with the parody brand (fuel_stations.BRANDS: Ene, Migrul, SOKAR; OP for IP, "Euro Servici"),
its posts, the price totems and the shop signs (migrulino, Mia). The old survey canopy, its posts and anything of
the building meshes inside its footprint are cut out by triangle centroid (da_renato.rewrite_dae).

The three hand stations that had pumps but no refuelling in the game (Coop Pronto, SOKAR Bioggio, BIVO Curio) get
their refuel points here too: a stop area and a pump icon for every side of every dispenser, the station in
facilities.facilities.json, a zone in facilities.sites.json (as distributori_magliaso.refuel).

A finishing step (after pura_arrivo, before props_off_road); alone: python build_level.py --finish benzinai.
Not idempotent: it refuses a level that has its materials already.
"""
import json, math, os, shutil, tempfile, time, zipfile, zlib
import numpy as np
from PIL import Image, ImageDraw
import bng
from area import here
import optimize_level
import da_renato as dr
import fuel_stations as fs
import distributori_magliaso as dm
from distributori_magliaso import Frame, Mesh, Ground, Cells, RIGHT, NORM
from config import LEVEL_NAME

GROUP = "benzinai"
ITALY = "/levels/italy/art/shapes/buildings/"
INTER_B, INTER_BL = dm.INTER_B, dm.INTER_BL
CUT_GROUPS = ("buildings", "props/shopfronts", "props/fuel")
CLEAR_H = 4.7          # m: the canopy's ceiling over the highest corner of the forecourt under it
FASCIA = 0.9           # m
ISLAND_W = 1.3         # m: the Italy concrete base (9 x 3 m) is scaled to this width and to the island's length
BASE_L, BASE_W = 9.0, 3.0
PUMP_FACE = {"pump_a": 0.46, "pump_b": 0.33, "pump_c": 0.23}    # m from a dispenser's axis to its face (its DAE)
TOTEM_CLEAR = 0.8      # m from the edge of an AI road's carriageway to a totem at least

WHITE = (242, 242, 238)
ENI_YELLOW = (255, 206, 0)
ENI_GREY = (184, 186, 186)
MIG_ORANGE = (245, 115, 0)
MIG_DARK = (62, 64, 68)
SOK_BLUE = (10, 70, 150)
SOK_RED = (220, 35, 40)
OP_BLUE = (0, 60, 140)
OP_YELLOW = (255, 200, 0)
CONC = (182, 180, 174)


# ------------------------------------------------------------------ the brand pictures
def _led(d, box, s, col, font):
    x0, y0, x1, y1 = box
    d.rectangle(box, fill=(16, 16, 18))
    d.text((x1 - (x1 - x0) * 0.05, (y0 + y1) / 2), s, font=font, fill=col, anchor="rm")


def _totem(head, head_draw, body, rows, foot=None):
    """A price totem picture 500 x 1800: the brand head, the grades with LED prices, a foot band."""
    F = dr._font
    im = Image.new("RGBA", (500, 1800), body + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 499, 470], fill=head)
    head_draw(d, (0, 0, 500, 470))
    for i, (g, c, p) in enumerate(rows):
        y = 530 + 230 * i
        d.rectangle([30, y, 170, y + 170], fill=c)
        dr._ctext(d, (30, y, 170, y + 170), g, F(INTER_B, 50 if len(g) > 3 else 70), (255, 255, 255))
        _led(d, (190, y, 480, y + 170), p, (250, 70, 40), F(INTER_B, 112))
    if foot:
        foot(d, (0, 1500, 500, 1800))
    return im


def textures(extra=None):
    """The atlas; extra(A) may add cells before packing (benzinai_auto's other brands)."""
    A = Cells()
    F = dr._font
    # ---- Ene (the Eni look-alike of distributori_magliaso: the six-legged beast on yellow)
    im = Image.new("RGBA", (1200, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 300, 280], fill=ENI_YELLOW + (255,))
    dm._dog(d, (40, 50, 280, 260), (20, 20, 20))
    d.text((340, 150), "ene", font=F(INTER_BL, 230), fill=(25, 25, 25, 255), anchor="lm")
    A.put("ene_letters", im)

    def ene_head(d, b):
        dm._dog(d, (60, 50, 440, 420), (20, 20, 20))
    A.put("ene_totem", _totem(ENI_YELLOW, ene_head, ENI_GREY,
                              (("95", (0, 150, 70), "1.79"), ("98", (0, 150, 70), "1.90"), ("diesel", (230, 190, 0), "1.87"))))
    im = Image.new("RGBA", (1200, 200), (250, 250, 250, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 200, 199], fill=ENI_YELLOW)
    dm._dog(d, (20, 30, 180, 175), (20, 20, 20))
    d.text((240, 100), "ene wash", font=F(INTER_B, 120), fill=(30, 30, 30), anchor="lm")
    A.put("ene_wash", im)
    # ---- Migrul (Migrol look-alike: white name on dark grey, the orange drop) and the migrulino shop
    im = Image.new("RGBA", (1400, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fs.emblem(d, "drop", (20, 20, 280, 280), MIG_ORANGE, (0, 125, 70))
    d.text((320, 150), "MIGRUL", font=F(INTER_BL, 210), fill=(250, 250, 250, 255), anchor="lm")
    A.put("migrul_letters", im)

    def mig_head(d, b):
        d.rectangle([0, 0, 499, 470], fill=MIG_DARK)
        fs.emblem(d, "drop", (150, 40, 350, 240), MIG_ORANGE, (0, 125, 70))
        dr._ctext(d, (0, 270, 500, 420), "MIGRUL", F(INTER_BL, 110), (250, 250, 250))
    A.put("migrul_totem", _totem(MIG_DARK, mig_head, (236, 236, 234),
                                 (("95", (0, 140, 70), "1.76"), ("98", (0, 90, 170), "1.88"), ("diesel", (30, 30, 30), "1.85"))))
    im = Image.new("RGBA", (1400, 300), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1399, 299], outline=MIG_ORANGE, width=10)
    dr._ctext(d, (0, 0, 1400, 300), "migrulino", F(INTER_BL, 200), MIG_ORANGE)
    A.put("migrulino", im)
    # ---- SOKAR (SOCAR look-alike: blue letters on white, the three-colour flame)
    im = Image.new("RGBA", (1400, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k, c in enumerate(((0, 150, 220), SOK_RED, (20, 160, 70))):
        d.ellipse([60 + 40 * k, 40 + 30 * k, 200 + 40 * k, 260], fill=c)
    d.text((320, 150), "SOKAR", font=F(INTER_BL, 210), fill=SOK_BLUE + (255,), anchor="lm")
    A.put("sokar_letters", im)

    def sok_head(d, b):
        d.rectangle([0, 0, 499, 470], fill=(20, 24, 30))
        for k, c in enumerate(((0, 150, 220), SOK_RED, (20, 160, 70))):
            d.ellipse([170 + 30 * k, 40 + 25 * k, 270 + 30 * k, 220], fill=c)
        dr._ctext(d, (0, 270, 500, 420), "SOKAR", F(INTER_BL, 110), (250, 250, 250))

    def sok_foot(d, b):
        d.rectangle([20, 1540, 479, 1660], fill=SOK_BLUE)
        dr._ctext(d, (20, 1540, 480, 1660), "VELVOT", F(INTER_BL, 80), (255, 255, 255))
    A.put("sokar_totem", _totem((20, 24, 30), sok_head, (24, 28, 34),
                                (("95", (0, 140, 70), "1.77"), ("98", (0, 90, 170), "1.89"), ("diesel", (60, 60, 60), "1.86")),
                                sok_foot))
    im = Image.new("RGBA", (800, 300), (250, 250, 248, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 799, 299], outline=(200, 30, 40), width=12)
    dr._ctext(d, (0, 0, 800, 300), "Mia", F(INTER_BL, 200), (200, 30, 40))
    A.put("mia", im)
    # ---- OP / Euro Servici (IP look-alike: the yellow and blue square)
    im = Image.new("RGBA", (1600, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 280, 280], fill=OP_YELLOW)
    d.polygon([(20, 280), (280, 20), (280, 280)], fill=OP_BLUE)
    dr._ctext(d, (20, 20, 280, 280), "op", F(INTER_BL, 170), (255, 255, 255))
    d.text((320, 150), "EURO SERVICI", font=F(INTER_BL, 150), fill=OP_BLUE + (255,), anchor="lm")
    A.put("op_letters", im)

    def op_head(d, b):
        d.rectangle([60, 40, 440, 420], fill=OP_YELLOW)
        d.polygon([(60, 420), (440, 40), (440, 420)], fill=OP_BLUE)
        dr._ctext(d, (60, 40, 440, 420), "op", F(INTER_BL, 240), (255, 255, 255))
    A.put("op_totem", _totem((245, 245, 245), op_head, OP_BLUE,
                             (("95", (0, 150, 70), "1.78"), ("98", (0, 150, 70), "1.90"), ("diesel", (40, 40, 40), "1.86"))))
    if extra:
        extra(A)
    aspect = {k: im.size[0] / im.size[1] for k, im in A.ims.items()}
    while True:
        try:
            packed = A.pack(4096)
            break
        except ValueError:                                  # a city zone has 11 brands (Lugano): smaller pictures
            A.ims = {k: im.resize((max(1, im.size[0] * 4 // 5), max(1, im.size[1] * 4 // 5)), Image.LANCZOS)
                     for k, im in A.ims.items()}
    A = packed
    A.aspect = aspect
    files = {"t_benzinai_atlas.png": A.im}
    # the cut-out letters take their opacity from opacityMap only (BeamNG 1.5 materials ignore the colour's alpha)
    a = np.asarray(A.im)[..., 3]
    files["t_benzinai_atlas_o.data.png"] = Image.fromarray(np.dstack([a, a, a]).astype(np.uint8), "RGB")
    n = 256
    im = Image.new("RGB", (n, n), (238, 238, 236))
    d = ImageDraw.Draw(im)
    for k in range(0, n, n // 4):
        d.line([k, 0, k, n], fill=(214, 215, 213), width=2)
    d.rectangle([n * 0.36, n * 0.42, n * 0.64, n * 0.58], fill=(255, 255, 250), outline=(180, 180, 178), width=3)
    files["t_benzinai_ceiling.png"] = im
    files["t_benzinai_white.png"] = Image.new("RGB", (8, 8), (255, 255, 255))
    return files, A


def materials(rel):
    L = f"/levels/{LEVEL_NAME}/{rel}"
    return [
        bng.material("mp_benzinai_metal", color_map=f"{L}/t_benzinai_white.png", roughness=0.45, metallic=0.3,
                     vert_color=True, ground_type="METAL"),
        bng.material("mp_benzinai_ceiling", color_map=f"{L}/t_benzinai_ceiling.png", roughness=0.4, ground_type="METAL"),
        bng.material("mp_benzinai_atlas", color_map=f"{L}/t_benzinai_atlas.png", roughness=0.5, ground_type="METAL"),
        bng.material("mp_benzinai_cut", color_map=f"{L}/t_benzinai_atlas.png", roughness=0.4, alpha_test=60,
                     ground_type="METAL", detail={"opacityMap": f"{L}/t_benzinai_atlas_o.data.png"}),
    ]


# ------------------------------------------------------------------ a station
class Station:
    def __init__(self, key, F, ground, A, roads):
        self.key, self.F, self.ground, self.A, self.roads = key, F, ground, A, roads
        self.m = Mesh(F)          # with collision
        self.d = Mesh(F)          # decor, no collision
        self.items = []           # Italy kit TSStatics
        self.pumps = []           # (stop point xy, unit direction along the island, z)
        self.rng = np.random.default_rng(zlib.crc32(key.encode()))

    def g(self, u, v):
        x, y = self.F.W(u, v, 0)[:2]
        return self.ground.xy(x, y)

    def gmax(self, pts):
        return max(self.g(u, v) for u, v in pts)

    def theta(self, along="u", flip=False):
        d = self.F.T if along == "u" else self.F.N
        d = -d if flip else d
        return math.atan2(d[1], d[0])

    def kit(self, name, u, v, z, along="u", flip=False, scale=None, collide=True):
        """One piece of Italy's petrol station kit, its x along u (or v), at frame (u, v) and height z."""
        x, y = self.F.W(u, v, 0)[:2]
        o = bng.tsstatic(ITALY + name + ".DAE", (round(float(x), 3), round(float(y), 3), round(float(z), 3)),
                         rot=[round(c, 6) for c in bng.rot_local_x_to(self.theta(along, flip))], scale=scale,
                         collision=collide)
        if collide:
            o["collisionType"] = "Collision Mesh"          # the kit's own collision meshes (as Italy's prefabs)
        o["__parent"] = GROUP
        self.items.append(o)
        return o

    def canopy(self, u0, u1, v0, v1, zc, base, bands=(), letters=None, sides=("u0", "u1", "v0", "v1")):
        """Ceiling (lights), slab, the fascia all round in the base colour with bands [(z0, z1, colour)] from its
        bottom, the brand letters standing on the fascia of the listed sides."""
        m, d, A = self.m, self.d, self.A
        zt = zc + FASCIA
        ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        d.poly_flat("mp_benzinai_ceiling", ring[::-1], zc, False, (255, 255, 255), tile=2.5)
        m.poly_flat("mp_benzinai_metal", ring, zt - 0.05, True, (170, 172, 172))
        e = 0.06
        edges = {"v0": ((u0, v0), (u1, v0), (0, -1)), "u1": ((u1, v0), (u1, v1), (1, 0)),
                 "v1": ((u1, v1), (u0, v1), (0, 1)), "u0": ((u0, v1), (u0, v0), (-1, 0))}
        for a, b, o in edges.values():
            o2 = np.array(o, float)
            a2, b2 = np.array(a) + o2 * e, np.array(b) + o2 * e
            m.wall("mp_benzinai_metal", a2, b2, zc, zt, o, base)
            for z0, z1, col in bands:
                m.wall("mp_benzinai_metal", a2 + o2 * 0.012, b2 + o2 * 0.012, zc + z0, zc + z1, o, col)
            m.face("mp_benzinai_metal", (a[0], a[1], zt), (b[0], b[1], zt), (b2[0], b2[1], zt), (a2[0], a2[1], zt),
                   (0, 0, 1), base)
        # recessed lights
        for uu in np.arange(u0 + 1.5, u1 - 1.0, 3.0):
            for vv in np.arange(v0 + 1.5, v1 - 1.0, 3.0):
                d.box("mp_benzinai_metal", uu - 0.5, uu + 0.5, vv - 0.15, vv + 0.15, zc - 0.04, zc, (252, 252, 244),
                      skip=("+z",))
        if letters:
            cell, w = letters
            asp = A.aspect[cell]
            face = {"v0": ("-v", ((u0 + u1) / 2, v0 - e)), "v1": ("+v", ((u0 + u1) / 2, v1 + e)),
                    "u0": ("-u", (u0 - e, (v0 + v1) / 2)), "u1": ("+u", (u1 + e, (v0 + v1) / 2))}
            for s in sides:
                f, (cu, cv) = face[s]
                span = (u1 - u0) if s in ("v0", "v1") else (v1 - v0)
                ww = min(w, span * 0.8, FASCIA * 0.8 * asp)
                hh = ww / asp
                d.sign("mp_benzinai_cut", cu, cv, zc + (FASCIA - hh) / 2, ww, hh, f, A, cell, off=0.03)
        return zt

    def post(self, u, v, zc, col, round_=False):
        g = self.g(u, v)
        if round_:
            self.m.cyl("mp_benzinai_metal", u, v, 0.18, g - 0.2, zc, col, k=14)
        else:
            self.m.rbox("mp_benzinai_metal", u, v, 0.17, 0.17, g - 0.2, zc, col, skip=("-z", "+z"))

    def island(self, u0, u1, vc, pump="pump_b", n=2, extras=True):
        """Italy's concrete base scaled to the island, its dispensers on it (x along the island, one turned round),
        a payment terminal and a fire extinguisher at the ends; a refuel point on both sides of every dispenser."""
        L = u1 - u0
        uc = (u0 + u1) / 2
        g = min(self.g(u, vc) for u in np.linspace(u0, u1, 5))
        self.kit("italy_petrolstation_concrete_base", uc, vc, g - 0.1, scale=[round(L / BASE_L, 4),
                                                                              round(ISLAND_W / BASE_W, 4), 1.0])
        zt = g + 0.1                                   # the base's top (0.2 over its origin)
        spots = [u0 + L * (k + 0.5) / n for k in range(n)] if n > 1 else [uc]
        for k, us in enumerate(spots):
            self.kit("italy_petrolstation_" + pump, us, vc, zt, flip=bool(k % 2))
            for s in (1, -1):
                p = self.F.W(us, vc + s * (PUMP_FACE[pump] + fs.PUMP_OFF), 0)[:2]
                self.pumps.append((p, self.F.T.copy(), g))
        if extras:
            self.kit("italy_petrolstation_POS", u1 - 0.45, vc, zt, along="v")
            self.kit("italy_petrolstation_fireext", u0 + 0.35, vc + 0.35, zt, collide=False)
        return zt

    def clear_of_roads(self, u, v, step=(0.0, -1.0)):
        """Move a point of the frame along step until it is TOTEM_CLEAR off every AI road's carriageway."""
        for _ in range(12):
            x, y = self.F.W(u, v, 0)[:2]
            if self.roads.clear(x, y, TOTEM_CLEAR):
                return u, v
            u, v = u + step[0], v + step[1]
        return u, v

    def totem(self, u, v, cell, w=1.3, h=5.5, facing=("+u", "-u"), col=(236, 236, 234), step=(0.0, -1.0)):
        m, d, A = self.m, self.d, self.A
        u, v = self.clear_of_roads(u, v, step)
        g = self.g(u, v)
        depth = 0.35
        across = facing[0] in ("+u", "-u")
        hu, hv = (depth / 2, w / 2) if across else (w / 2, depth / 2)
        m.rbox("mp_benzinai_metal", u, v, hu + 0.15, hv + 0.15, g - 0.3, g + 0.2, CONC)
        m.rbox("mp_benzinai_metal", u, v, hu, hv, g + 0.2, g + h, col)
        for f in facing:
            d.sign("mp_benzinai_atlas", u, v, g + 0.5, w * 0.94, h - 0.6, f, A, cell, off=depth / 2 + 0.01)
        return u, v

    def board(self, u, v, z0, w, h, cell, facing):
        self.d.sign("mp_benzinai_atlas", u, v, z0, w, h, facing, self.A, cell, off=0.02)


class Roads:
    """The AI roads' carriageways (centre lines with their widths) near the stations."""

    def __init__(self, root, lv, centres, R=120.0):
        segs = []
        p = os.path.join(root, lv, "main", "MissionGroup", "AIRoads")
        for dp, _, fns in os.walk(p):
            if "items.level.json" not in fns:
                continue
            for l in open(os.path.join(dp, "items.level.json")):
                if not l.strip():
                    continue
                o = json.loads(l)
                nd = np.asarray(o.get("nodes") or [], float)
                if len(nd) < 2:
                    continue
                if not any((np.hypot(nd[:, 0] - c[0], nd[:, 1] - c[1]) < R).any() for c in centres):
                    continue
                for a, b in zip(nd[:-1], nd[1:]):
                    segs.append((a[0], a[1], b[0], b[1], (a[3] + b[3]) / 4))
        self.S = np.asarray(segs, float).reshape(-1, 5)

    def clear(self, x, y, margin):
        if not len(self.S):
            return True
        ax, ay, bx, by, hw = self.S.T
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / np.maximum(dx * dx + dy * dy, 1e-9), 0, 1)
        dist = np.hypot(ax + t * dx - x, ay + t * dy - y)
        return bool((dist > hw + margin).all())


# ------------------------------------------------------------------ the stations
# frames from the survey canopies measured on the built level and the SWISSIMAGE crops (u along the canopy's long
# side, v to the right of u; the corners in the comments)
ENI_TRESA = Frame((-5897.9, 1377.6), 98.0)     # canopies u 0..8.58 and 11.0..19.6, v -6.5..0 (v = 0 by the road)
ENI_MANNO = Frame((3795.0, 4079.0), 113.9)     # canopy u 0..23.4, v 0..11.4 (the shop is north of v = 0)
MIGROL = Frame((4075.0, 4591.0), 30.3)         # canopy u 0..33.5, v -10.6..0 (road at v > 0, shop at v < -10.6)
SOCAR_C = Frame((322.3, -1763.7), 46.6)        # canopy u 0..17.2, v -7.1..0 (road at v > 0)
SOCAR_SHOP = Frame((315.25, -1768.5), 0.0)     # the east wall of the house "Mio", v = 0 its face, east
IP_C = Frame((666.7, -1323.6), 26.8)           # canopy u 0..20.4, v -7.0..0 (road at v > 0)


def eni_tresa(st):
    zc = st.gmax([(0, -6.5), (19.6, 0)]) + CLEAR_H - 0.3
    for u0, u1 in ((0.0, 8.58), (11.0, 19.6)):
        st.canopy(u0, u1, -6.5, 0.0, zc, ENI_GREY, bands=((FASCIA - 0.25, FASCIA, ENI_YELLOW),),
                  letters=("ene_letters", 4.2), sides=("v1", "u0", "u1"))
        for uu in (u0 + 0.8, u1 - 0.8):
            st.post(uu, -3.25, zc, (236, 236, 234), round_=True)
        st.island(u0 + 1.4, u1 - 1.4, -3.25, pump="pump_c", n=1)
    st.totem(9.8, -1.2, "ene_totem", w=1.1, h=4.6, col=ENI_GREY)
    return zc


def eni_manno(st):
    zc = st.gmax([(0, 0), (23.4, 0), (23.4, 11.4), (0, 11.4)]) + CLEAR_H
    st.canopy(0.0, 23.4, 0.0, 11.4, zc, ENI_GREY, bands=((FASCIA - 0.28, FASCIA, ENI_YELLOW),),
              letters=("ene_letters", 4.6), sides=("u0", "v1", "u1"))
    for vc in (3.2, 8.2):
        for u0, u1 in ((3.5, 10.5), (13.0, 20.0)):
            st.island(u0, u1, vc, pump="pump_b", n=2)
            st.post(u0 + 0.3, vc, zc, (236, 236, 234), round_=True)
            st.post(u1 - 0.3, vc, zc, (236, 236, 234), round_=True)
    st.totem(-4.5, 10.5, "ene_totem", w=1.5, h=7.0, col=ENI_GREY, step=(-1.0, 0.0))
    return zc


def migrol(st):
    zc = st.gmax([(0, 0), (33.5, 0), (33.5, -10.6), (0, -10.6)]) + CLEAR_H
    st.canopy(0.0, 33.5, -10.6, 0.0, zc, MIG_DARK, bands=((0.0, 0.12, MIG_ORANGE),),
              letters=("migrul_letters", 5.0), sides=("v1", "u0", "u1"))
    for vc in (-3.0, -7.6):
        for u0, u1 in ((3.5, 10.5), (13.25, 20.25), (23.0, 30.0)):
            st.island(u0, u1, vc, pump="pump_a", n=2)
            st.post(u0 + 0.3, vc, zc, (200, 40, 30))
            st.post(u1 - 0.3, vc, zc, (200, 40, 30))
    g = st.g(20.0, -10.8)
    st.board(16.75, -10.75, g + 2.7, 4.2, 0.9, "migrulino", "+v")
    st.totem(36.0, -1.0, "migrul_totem", w=1.4, h=6.0, col=MIG_DARK, step=(0.0, -1.0))
    return zc


def socar_caslano(st):
    zc = st.gmax([(0, 0), (17.2, 0), (17.2, -7.1), (0, -7.1)]) + CLEAR_H
    st.canopy(0.0, 17.2, -7.1, 0.0, zc, WHITE, bands=((0.0, 0.1, SOK_BLUE),),
              letters=("sokar_letters", 4.6), sides=("v1", "u0", "u1"))
    for u0, u1 in ((2.0, 8.0), (9.2, 15.2)):
        st.island(u0, u1, -3.55, pump="pump_b", n=2)
        st.post(u0 + 0.3, -3.55, zc, (225, 227, 229))
        st.post(u1 - 0.3, -3.55, zc, (225, 227, 229))
    st.totem(-3.0, 0.5, "sokar_totem", w=1.3, h=5.5, col=(24, 28, 34), step=(0.0, -1.0))
    # the shop "Mio" (parody "Mia") in the house beside the canopy: its sign on the wall to the forecourt
    sh = Station("socar_shop", SOCAR_SHOP, st.ground, st.A, st.roads)
    gs = sh.g(8.0, 0.5)
    sh.board(8.0, 0.0, gs + 2.7, 2.4, 0.9, "mia", "+v")
    return zc, sh


def ip_caslano(st):
    zc = st.gmax([(0, 0), (20.4, 0), (20.4, -7.0), (0, -7.0)]) + CLEAR_H
    st.canopy(0.0, 20.4, -7.0, 0.0, zc, WHITE, bands=((0.0, 0.25, OP_BLUE),),
              letters=("op_letters", 6.0), sides=("v1", "u0", "u1"))
    for u0, u1 in ((2.5, 9.5), (11.0, 18.0)):
        st.island(u0, u1, -3.5, pump="pump_b", n=2)
        st.post(u0 + 0.3, -3.5, zc, (40, 80, 160))
        st.post(u1 - 0.3, -3.5, zc, (40, 80, 160))
    st.totem(-3.0, 0.5, "op_totem", w=1.3, h=5.5, col=OP_BLUE, step=(0.0, -1.0))
    return zc


# key, frame, builder, title in the game, canopy rectangles to cut (u0, u1, v0, v1), zone rectangle
SITES = (
    ("eni_tresa", ENI_TRESA, eni_tresa, "Ene Tresa", [(-0.4, 9.0, -6.9, 0.4), (10.6, 20.0, -6.9, 0.4)], (-1, 21, -7.5, 1)),
    ("eni_manno", ENI_MANNO, eni_manno, "Ene Manno", [(-0.4, 23.8, -0.2, 11.8)], (-1, 24.5, -1, 12.5)),
    ("migrol_manno", MIGROL, migrol, "Migrul Manno", [(-0.4, 33.9, -10.3, 0.4)], (-1, 34.5, -10.5, 1.5)),
    ("socar_caslano", SOCAR_C, socar_caslano, "SOKAR Caslano", [(-0.4, 17.6, -7.5, 0.4)], (-1, 18.5, -8, 1.5)),
    ("ip_caslano", IP_C, ip_caslano, "Euro Servici Caslano", [(-0.4, 20.8, -7.4, 0.4)], (-1, 21.5, -8, 1.5)),
)


def cut_rule_for(sites, ground):
    """Triangles to drop: centroid inside a canopy rectangle, between the ground - 1 m and 9 m over it."""
    def rule(c):
        r = np.zeros(c.shape[:-1], bool)
        for _, F, _, _, rects, _ in sites:
            u, v = F.uv(c)
            for u0, u1, v0, v1 in rects:
                inside = (u > u0) & (u < u1) & (v > v0) & (v < v1)
                if not inside.any():
                    continue
                cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
                x, y = F.W(cu, cv, 0)[:2]
                g = ground.xy(x, y)
                r |= inside & (c[..., 2] > g - 1.0) & (c[..., 2] < g + 9.0)
        return r
    return rule


# ------------------------------------------------------------------ refuel points (of these and of three earlier stations)
def existing_pumps(ground):
    """The dispensers of the hand stations that have no refuel points: (key, title, [(stop xy, along, z)], zone)."""
    out = []
    # Coop Pronto (negozi_magliaso frame: O, T at 35.2 deg, N to the road); islands along u at v 1.2 / 8.0
    import negozi_magliaso as nm
    if here(*nm.W(91.0, 1.2, 0)[:2]):
        P = []
        for vv in (1.2, 8.0):
            for uu in (91.0, 96.0):
                z = ground.xy(*nm.W(uu, vv, 0)[:2])
                for s in (1, -1):
                    P.append((nm.W(uu, vv + s * (0.28 + fs.PUMP_OFF), 0)[:2], nm.T.copy(), z))
        zone = [nm.W(a, b, 0)[:2] for a, b in ((81.2, -2.85), (105.9, -2.85), (105.9, 11.39), (81.2, 11.39))]
        out.append(("coop_pronto", "Coup Pronto Magliaso", P, zone))
    # SOKAR Bioggio (bioggio.SocarCanopy: dispensers at u 3.6 / 10.2, v 6.1, faces to -u / +u, islands along v)
    import bioggio
    F = bioggio.SocarCanopy.F
    if here(*F.W(3.6, 6.1, 0)[:2]):
        P = []
        for uu in (3.6, 10.2):
            z = ground.xy(*F.W(uu, 6.1, 0)[:2])
            for s in (1, -1):
                P.append((F.W(uu + s * (0.3 + fs.PUMP_OFF), 6.1, 0)[:2], F.N.copy(), z))
        zone = [F.W(a, b, 0)[:2] for a, b in ((-0.5, -0.5), (14.3, -0.5), (14.3, 12.7), (-0.5, 12.7))]
        out.append(("sokar_bioggio", "SOKAR Bioggio", P, zone))
    # Garage BIVO at Curio (curio_bedigliora.FUEL_F: one dispenser at u -3.0, v 1.75, faces to -u / +u)
    import curio_bedigliora as cb
    F = cb.FUEL_F
    if here(*F.W(-3.0, 1.75, 0)[:2]):
        P = [(F.W(-3.0 + s * (0.55 + fs.PUMP_OFF), 1.75, 0)[:2], F.N.copy(), cb.FUEL_ZG) for s in (1, -1)]
        zone = [F.W(a, b, 0)[:2] for a, b in ((-6.5, -0.3), (0.5, -0.3), (0.5, 4.5), (-6.5, 4.5))]
        out.append(("bivo_curio", "BIVO Curio", P, zone))
    return out


def refuel(zi, lv, stations, new_files):
    """A stop area and a pump icon for every side of every dispenser, the station in facilities.facilities.json and
    its zone in facilities.sites.json (oldId on every zone: the game stops loading the level without it)."""
    objs = []
    fac_p, sites_p = f"{lv}/facilities/facilities.facilities.json", f"{lv}/facilities.sites.json"
    fac = json.loads(new_files.get(fac_p) or zi.read(fac_p)) if (fac_p in new_files or fac_p in zi.NameToInfo) \
        else {"gasStations": []}
    sites = json.loads(zi.read(sites_p)) if sites_p in zi.NameToInfo else {
        "description": "The petrol stations of the map", "dir": f"/levels/{LEVEL_NAME}/", "filename": "facilities.sites.json",
        "name": "facilities.sites.json", "locations": {}, "parkingSpots": [], "zones": []}
    have = {s.get("name") for s in fac.get("gasStations", [])}
    old_id = max([z.get("oldId", 0) for z in sites.get("zones", [])] + [0])
    added = []
    for key, title, pumps, zone in stations:
        if title in have:
            continue
        node = f"benzinaio_{key}"
        pl = []
        for k, (p, u, z) in enumerate(pumps, 1):
            rot = [round(v, 6) for v in bng.rot_local_x_to(math.atan2(u[1], u[0]))]
            area, icon = f"{node}_pump_area_{k}", f"{node}_pump_icon_{k}"
            objs.append({"name": icon, "class": "BeamNGPointOfInterest", "persistentId": bng.pid(), "__parent": GROUP,
                         "position": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z) + 1.75, 3)],
                         "rotationMatrix": rot, "scale": [0.1, 0.1, 0.1]})
            objs.append({"name": area, "class": "BeamNGGameplayArea", "persistentId": bng.pid(), "__parent": GROUP,
                         "position": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(z), 3)],
                         "rotationMatrix": rot, "scale": fs.PUMP_AREA})
            pl.append([area, icon])
        fac.setdefault("gasStations", []).append({"name": title, "description": "Benzina, diesel", "preview": "fuel.jpg",
                                                  "energyTypes": ["gasoline", "diesel", "unknown"], "pumps": pl})
        old_id += 1
        Z = float(np.median([z for _, _, z in pumps]))
        sites.setdefault("zones", []).append({
            "name": node, "oldId": old_id, "color": [1, 1, 1],
            "customFields": {"values": {}, "names": {}, "tags": {}, "types": {}},
            "bot": {"active": False, "normal": [0, 0, -1], "pos": [0, 0, -10]},
            "top": {"active": False, "normal": [0, 0, 1], "pos": [0, 0, 10]},
            "vertices": [[round(float(x), 3), round(float(y), 3), round(Z, 3)] for x, y in zone]})
        added.append((title, len(pl)))
    new_files[fac_p] = json.dumps(fac, indent=1).encode("utf-8")
    new_files[sites_p] = json.dumps(sites, indent=1).encode("utf-8")
    if f"{lv}/facilities/fuel.jpg" not in zi.NameToInfo:
        import io
        b = io.BytesIO()
        Image.new("RGB", (256, 256), (240, 200, 0)).save(b, "JPEG")
        new_files[f"{lv}/facilities/fuel.jpg"] = b.getvalue()
    return objs, added


# ------------------------------------------------------------------ the step
def benzinai_step(root, report=None):
    t0 = time.time()
    zi = bng.LevelFiles(root)
    lv = f"levels/{LEVEL_NAME}"
    rel = f"art/shapes/{GROUP}"
    if f"{lv}/{rel}/{GROUP}.materials.json" in zi.NameToInfo:
        print("benzinai: the level has the stations already, nothing done", flush=True)
        return 0
    ground = Ground(root, lv)
    new_files, stats = {}, {"removed": {}}
    gone, drop = set(), {}
    here_sites = [s for s in SITES if here(*s[1].W(10, 0, 0)[:2])]      # a Ticino zone: its own stations
    centres = [F.W(10, 0, 0)[:2] for _, F, _, _, _, _ in here_sites]
    rule = cut_rule_for(here_sites, ground)
    for f in zi.namelist():
        if not f.endswith("items.level.json") or not any(f"/MissionGroup/{g}/" in f for g in CUT_GROUPS):
            continue
        for l in zi.read(f).decode("utf-8").splitlines():
            if not l.strip():
                continue
            o = json.loads(l)
            sn = o.get("shapeName", "").lstrip("/")
            if o.get("class") != "TSStatic" or sn not in zi.NameToInfo or not sn.endswith(".dae"):
                continue
            pos = np.asarray(o.get("position", [0, 0, 0]), np.float64)
            if any(abs(x) > 1e-6 for x in (o.get("rotationMatrix") or [1, 0, 0, 0, 1, 0, 0, 0, 1])[1:4]):
                continue
            s = new_files[sn].decode("utf-8") if sn in new_files else zi.read(sn).decode("utf-8")
            V = optimize_level.parse(s)[0] + pos
            if not any((np.hypot(V[:, 0] - c[0], V[:, 1] - c[1]) < 70).any() for c in centres):
                continue
            s2, nrem, _ = dr.rewrite_dae(s, pos, rule)
            if nrem:
                stats["removed"][sn.rsplit("/", 1)[1]] = nrem
                if "<triangles" in s2:
                    new_files[sn] = s2.encode("utf-8")
                else:
                    gone.add(sn)
                    new_files.pop(sn, None)
                    drop.setdefault(f, set()).add(o.get("persistentId"))
    for f, ids in drop.items():
        keep = [l for l in zi.read(f).decode("utf-8").splitlines() if l.strip() and json.loads(l).get("persistentId") not in ids]
        new_files[f] = ("\n".join(keep) + "\n").encode("utf-8")
    stats["objects_dropped"] = sorted(g.rsplit("/", 1)[1] for g in gone)
    print("benzinai: old pieces removed %s, emptied shapes dropped %s" % (stats["removed"], stats["objects_dropped"]),
          flush=True)
    files, A = textures()
    roads = Roads(root, lv, centres)
    tmpd = tempfile.mkdtemp(prefix="benz_")
    items, built = [], []
    for key, F, fn, title, rects, zone in here_sites:
        st = Station(key, F, ground, A, roads)
        r = fn(st)
        extra = []
        if isinstance(r, tuple):
            r, *extra = r
        stats[key] = {"canopy_ceiling": round(float(r), 2), "pumps": len(st.pumps) // 2, "refuel_points": len(st.pumps),
                      "italy_pieces": len(st.items)}
        origin = np.array([*F.W(10, 0, 0)[:2], round(st.g(10, 0), 1)])
        meshes = [(st.m, "", True), (st.d, "_decor", False)] + [(e.d, f"_decor{i + 1}", False) for i, e in enumerate(extra)]
        for mesh, kind, col in meshes:
            if not mesh.parts:
                continue
            name = f"benzinaio_{key}{kind}"
            mb = mesh.builder(origin)
            stats[key]["triangles" + kind] = mb.triangle_count()
            p = os.path.join(tmpd, name + ".dae")
            mb.write_dae(p, name=name, origin=origin, detail=2, orient=False)
            sp = f"{lv}/{rel}/{name}.dae"
            new_files[sp] = open(p, "rb").read()
            o = bng.tsstatic("/" + sp, origin, collision=col)
            o["__parent"] = GROUP
            items.append(o)
        items += st.items
        zw = [F.W(a, b, 0)[:2] for a, b in ((zone[0], zone[2]), (zone[1], zone[2]), (zone[1], zone[3]), (zone[0], zone[3]))]
        built.append((key, title, st.pumps, zw))
    built += existing_pumps(ground)
    objs, added = refuel(zi, lv, built, new_files)
    items += objs
    stats["refuel_added"] = added
    for fn_, im in files.items():
        p = os.path.join(tmpd, fn_)
        im.save(p)
        new_files[f"{lv}/{rel}/{fn_}"] = open(p, "rb").read()
    p = os.path.join(tmpd, "m.json")
    bng.write_materials(p, materials(rel))
    new_files[f"{lv}/{rel}/{GROUP}.materials.json"] = open(p, "rb").read()
    shutil.rmtree(tmpd, ignore_errors=True)
    props_items = f"{lv}/main/MissionGroup/props/items.level.json"
    groups = [json.loads(l) for l in zi.read(props_items).decode("utf-8").splitlines() if l.strip()]
    if GROUP not in {g.get("name") for g in groups}:
        groups.append({"name": GROUP, "class": "SimGroup", "persistentId": bng.pid(), "__parent": "props"})
    new_files[props_items] = ("\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n").encode("utf-8")
    new_files[f"{lv}/main/MissionGroup/props/{GROUP}/items.level.json"] = \
        ("\n".join(json.dumps(o, separators=(",", ":")) for o in items) + "\n").encode("utf-8")
    with zi.writer() as zo:
        for inf in zi.infolist():
            if inf.filename in gone:
                continue
            if inf.filename in new_files:
                zo.writestr(inf, new_files.pop(inf.filename))
            else:
                zo.writestr(inf, zi.read(inf))
        now = time.localtime()[:6]
        for name, data in sorted(new_files.items()):
            zo.writestr(zipfile.ZipInfo(name, now), data)
    print("benzinai: %s, refuel %s, written in %.0f s" % (
        {k: v for k, v in stats.items() if k not in ("removed", "objects_dropped", "refuel_added")}, added,
        time.time() - t0), flush=True)
    if report:
        os.makedirs(os.path.dirname(os.path.abspath(report)), exist_ok=True)
        json.dump(stats, open(report, "w"), indent=1)
    return 0


if __name__ == "__main__":
    import sys
    benzinai_step(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
