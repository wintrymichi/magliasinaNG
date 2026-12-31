"""The road tunnel under the railway at the end of Via Zurigo at Lugano (Via Romeo Manzoni, "tunnel di Besso"), FINISH step "via_zurigo_tunnel", zone
ti_1_0; nothing elsewhere (2026-12-30, michi: "fino al tunnel compreso"). The step "tunnels" builds a flat box of concrete there; the real one is a
vaulted tube of 1970 stone and concrete: grey ashlar portals, on the town's side with rusticated pink granite towers, voussoirs and a key stone, inside a
stained vault with one row of twin lamps at the crown and white tiles along both kerbs.

The carriageway, the pavements, the paint and the lights of "tunnels" stay; its walls, ceiling, panels, lamps and concrete portals go. The height of the
floor is read from its asphalt, so that a rebuilt tube still fits. Of the stone walls beside the mouths
go the faces that reach into the tube; squares of the ground in it are opened."""
import json
import os
import sys

import airolo
import airolo_portale as ap
import bng
import case_kit as ck
import da_renato as dr
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
import tunnels
import zone_steps
from airolo_kit import METAL, box
from breno import Frame
from case_kit import INTER_B, INTER_BL
from config import LEVEL_NAME
from gottardo_kit import ASHLAR, SMOOTH, hue
from manno_kit import materials as manno_materials
from PIL import Image, ImageDraw
from shapely.geometry import Polygon
from stazioni_kit import Side, m_flat

cz = airolo.cz
BETON = ap.BETON
GROUP = "via_zurigo_tunnel"
O, T = np.array([5972.007, 1818.57]), np.array([-0.9593, -0.2824])     # the middle of the east mouth, the way to the west
FRAME = Frame(O, O + T)                                              # u along the tube to the west, v to its left (south)
LENGTH = 68.7
GONE = ("mp_tunnel_panel", "mp_tunnel_wall", "mp_tunnel_portal", "mp_tunnel_base", "mp_tunnel_fixture")
HALF, SPRING, CROWN = 5.62, 2.3, 6.5                                 # the tube: half its width, the height of its upright walls, of its crown
EAST, WEST = -4.35, 73.05                                            # the faces of the two portals
WIDE = 8.4                                                           # half the width of a portal
LIDS = ((EAST + 3.3, 9.0), (59.0, WEST - 3.3))                       # where squares of the ground are opened behind the portals
PINK, PINK_D, GRANITE, STONE, STONE_D = (196, 160, 146), (178, 140, 128), (198, 194, 184), (142, 138, 128), (112, 108, 100)


def section(half=HALF, spring=SPRING, crown=CROWN, foot=-0.6, n=16):
    """The outline of the tube (v, height over the floor) from the left foot over the crown to the right one."""
    a = np.linspace(0, np.pi, n + 1)
    return [(half, foot), *((half * np.cos(t), spring + (crown - spring) * np.sin(t)) for t in a), (-half, foot)]


class Tubo:
    """The vault, its tiles and its lamps, the two portals. FLOOR: (height at u = 0, rise per metre), set by the step."""
    F, N, ZLO, ZHI = FRAME, None, 900.0, 901.0
    FLOOR = (323.55, 0.0485)

    def outline(self):
        return shapely.box(34.0, -0.1, 34.2, 0.1)

    def z(self, u):
        return self.FLOOR[0] + self.FLOOR[1] * u

    def build(self, A, g):
        self.vault(self.m, self.d)
        self.tiles(self.m, self.d, A)
        self.lamps(self.m, self.d)
        self.portal(A, EAST, -1, 335.35)
        self.portal(A, WEST, 1, 335.6)
        for a, b in LIDS:
            self.lid(self.m, a, b)
        for a, b in ((EAST - 0.2, 1.5), (LENGTH - 1.5, WEST + 0.2)):  # under the joints of the tube's road with the street's: the sky was seen through them
            w = HALF + 0.3
            self.m.face(BETON, *((u, v, self.z(u) - 0.15) for u, v in ((a, -w), (b, -w), (b, w), (a, w))), (0.0, 0.0, 1.0), hue(BETON, (66, 66, 68)), 4.0)

    # ------------------------------------------------------------------ inside
    def vault(self, m, d):
        Q = section()
        rng = np.random.default_rng(1970)
        U = np.linspace(EAST + 3.0, WEST - 3.0, 19)
        for i, (a, b) in enumerate(zip(U[:-1], U[1:])):
            tone = rng.uniform(0.92, 1.06)
            for (v0, h0), (v1, h1) in zip(Q[:-1], Q[1:]):
                n = np.array([h1 - h0, v0 - v1])                    # inwards
                n = n if n @ np.array([(v0 + v1) / 2, (h0 + h1) / 2 - 2.0]) < 0 else -n
                c = np.array((128, 125, 118)) * tone * (0.84 if min(h0, h1) < SPRING else 1.0)      # exhaust lies on the lower part
                m.face(BETON, (a, v0, self.z(a) + h0), (b, v0, self.z(b) + h0), (b, v1, self.z(b) + h1), (a, v1, self.z(a) + h1), (0.0, n[0], n[1]), hue(BETON, tuple(c)), 4.0)
            if i:                                                   # the joint between two lengths of concrete
                for (v0, h0), (v1, h1) in zip(Q[1:-2], Q[2:-1]):
                    k = 0.985
                    w = lambda v, h: (v * k, SPRING + (h - SPRING) * k)
                    p, q = w(v0, h0), w(v1, h1)
                    n = np.array([-(v0 + v1) / 2, -(h0 + h1) / 2 + SPRING])
                    d.face(BETON, (a - 0.05, p[0], self.z(a) + p[1]), (a + 0.05, p[0], self.z(a) + p[1]), (a + 0.05, q[0], self.z(a) + q[1]), (a - 0.05, q[0], self.z(a) + q[1]), (0.0, n[0], n[1]),
                           hue(BETON, (70, 68, 64)), 4.0)

    def tiles(self, m, d, A):
        a, b = EAST + 3.2, WEST - 3.2
        n = round((b - a) / 2.5)
        for q in (1, -1):
            for i in range(n):
                u0, u1 = a + i * (b - a) / n, a + (i + 1) * (b - a) / n
                p0, p1 = (u0, q * HALF), (u1, q * HALF)
                s = Side(p1, p0) if q < 0 else Side(p0, p1)          # its outside looks into the tube
                z = self.z((u0 + u1) / 2)
                s.box(m, 0.0, s.L, z - 0.4, z + 0.42, hue(BETON, (150, 147, 140)), 0.16, 0.0, BETON)
                m_flat(m, BETON, Polygon([s.uv(0), s.uv(s.L), s.uv(s.L, 0.16), s.uv(0, 0.16)]), z + 0.42, hue(BETON, (150, 147, 140)), 4.0)
                s.fill(d, A, "piastrelle", box(0.03, z + 0.45, s.L - 0.03, z + 2.35), 0.05)

    def lamps(self, m, d):
        for v in (-0.35, 0.35):
            m.tube(METAL, [m.F.W(u, v, self.z(u) + CROWN - 0.12) for u in (EAST + 3.2, WEST - 3.2)], 0.025, (52, 52, 54), 6)
        for u in np.arange(EAST + 5.0, WEST - 4.0, 5.0):
            z = self.z(u) + CROWN - 0.42
            for v in (-0.35, 0.35):
                m.box(METAL, u - 0.6, u + 0.6, v - 0.14, v + 0.14, z + 0.06, z + 0.18, (92, 94, 94))
                m.box(METAL, u - 0.55, u + 0.55, v - 0.1, v + 0.1, z, z + 0.06, (255, 214, 132))
                m.box(METAL, u - 0.03, u + 0.03, v - 0.03, v + 0.03, z + 0.18, z + 0.45, (92, 94, 94))

    def lid(self, m, a, b):
        """The earth over an opened stretch a..b of the tube: a stone top at the ground's height, its two sides down to the road."""
        z = 334.05
        m_flat(m, SMOOTH, box(a, -WIDE, b, WIDE), z, hue(SMOOTH, STONE), 3.0)
        for s in (Side((a, -WIDE), (b, -WIDE)), Side((b, WIDE), (a, WIDE))):
            s.panel(m, ASHLAR, box(0, self.z(a) - 1.0, s.L, z), hue(ASHLAR, STONE_D), 0.0)
        for s in (Side((b, -WIDE), (b, WIDE)), Side((a, WIDE), (a, -WIDE))):
            s.panel(m, ASHLAR, box(0, self.z(b) + CROWN + 0.1, s.L, z), hue(ASHLAR, STONE_D), 0.0)

    # ------------------------------------------------------------------ the portals
    def portal(self, A, u, way, top):
        """The face at u, seen from -u (way -1, the town) or from +u; x runs along it, WIDE in its middle."""
        m, d = self.m, self.d
        s = Side((u, WIDE), (u, -WIDE)) if way < 0 else Side((u, -WIDE), (u, WIDE))
        W, town, z0 = 2 * WIDE, way < 0, self.z(u)
        hole = Polygon([(WIDE + v, z0 + h) for v, h in section(foot=-3.0)])
        body = box(0, z0 - 1.2, W, top).difference(hole)
        stone = hue(ASHLAR, STONE if town else STONE_D)
        s.plate(m, body, stone, -3.4, 0.0, ASHLAR, 3.0)
        Side(s.b, s.a).panel(m, ASHLAR, box(0, z0 + CROWN + 0.4, W, top), stone, 3.4)
        m_flat(m, SMOOTH, Polygon([s.uv(0), s.uv(W), s.uv(W, -3.4), s.uv(0, -3.4)]), top, hue(SMOOTH, STONE), 3.0)
        for z in np.arange(z0 + 0.62, top - 1.1, 0.62):              # the courses
            j = box(2.2, z - 0.02, W - 2.2, z + 0.02).difference(hole.buffer(1.05))
            s.panel(d, SMOOTH, j, hue(SMOOTH, (92, 88, 82)), 0.008)
        self.voussoirs(s, z0, town)
        # the cornice on its corbels, the parapet
        light = hue(SMOOTH, PINK if town else GRANITE)
        s.box(m, 0, W, top - 0.98, top - 0.72, light, 0.42, 0.0, SMOOTH)
        m_flat(d, SMOOTH, Polygon([s.uv(0), s.uv(W), s.uv(W, 0.42), s.uv(0, 0.42)]), top - 0.72, light, 3.0)
        for x in np.arange(2.7, W - 2.5, 0.72):
            s.box(d, x - 0.12, x + 0.12, top - 1.32, top - 0.98, light, 0.3, 0.0, SMOOTH)
        s.box(m, 0, W, top - 0.1, top + 0.08, light, 0.16, -0.5, SMOOTH)
        if town:
            for x0 in (0.0, W - 2.15):
                self.tower(s, x0, x0 + 2.15, z0, top)
            sk.rail(m, d, [tuple(s.uv(x, -0.3)) for x in (2.3, W - 2.3)], top + 0.08, 1.0, (92, 98, 98))
            for cell, z in (("f_mil", 3.3), ("f_var", 2.95), ("f_aer", 2.6)):
                cz.plate_sign(m, d, A, s, 1.075, z0 + z, 1.7, 0.32, cell, 0.52)
            self.clock(m, d, A, u + 2.2)
        else:
            sk.rail(m, d, [tuple(s.uv(x, -0.3)) for x in (0.2, W - 0.2)], top + 0.08, 1.0, (92, 98, 98))
            for cell, x, w, h in (("s_lug", WIDE - 1.7, 2.6, 0.95), ("s_gan", WIDE + 1.7, 2.6, 0.95)):
                s.box(d, x - 0.04, x + 0.04, z0 + CROWN - 0.1, z0 + CROWN + 0.5, (120, 122, 124), 0.3, 0.2, METAL)
                cz.plate_sign(m, d, A, s, x, z0 + CROWN + 0.2 - h + 0.6, w, h, cell, 0.36)

    def voussoirs(self, s, z0, town):
        """The ring of cut stones round the mouth, two colours in turn, the jambs under it, the key stone."""
        a = np.linspace(0, np.pi, 20)
        w = 0.95
        P = lambda t, k: (WIDE + (HALF + k) * np.cos(t), z0 + SPRING + (CROWN - SPRING + k) * np.sin(t))
        col = (PINK, PINK_D) if town else (GRANITE, (182, 178, 168))
        for i, (t0, t1) in enumerate(zip(a[:-1], a[1:])):
            if i == 9:
                continue
            e = 0.0035
            q = Polygon([P(t0 + e, 0), P((t0 + t1) / 2, 0), P(t1 - e, 0), P(t1 - e, w), P((t0 + t1) / 2, w), P(t0 + e, w)])
            s.plate(self.m, q, hue(SMOOTH, col[i % 2]), -0.3, 0.14 + 0.05 * (i % 2), SMOOTH, 3.0)
        n = 4
        for k in range(n):
            z, h = z0 - 0.4 + k * (SPRING + 0.4) / n, (SPRING + 0.4) / n
            b = w + (0.0 if k % 2 else 0.12)
            for x in ((WIDE + HALF, WIDE + HALF + b), (WIDE - HALF - b, WIDE - HALF)):
                s.plate(self.m, box(x[0], z + 0.012, x[1], z + h - 0.012), hue(SMOOTH, col[k % 2]), -0.3, 0.14 + 0.05 * (k % 2), SMOOTH, 3.0)
        z = z0 + CROWN
        key = Polygon([(WIDE - 0.36, z - 0.16), (WIDE + 0.36, z - 0.16), (WIDE + 0.56, z + 1.2), (WIDE - 0.56, z + 1.2)])
        s.plate(self.m, key, hue(SMOOTH, col[0]), -0.3, 0.42, SMOOTH, 3.0)
        if town:                                                     # its carving: a shield between two scrolls
            g = Polygon([(WIDE - 0.27, z + 0.98), (WIDE + 0.27, z + 0.98), (WIDE + 0.27, z + 0.45), (WIDE, z + 0.12), (WIDE - 0.27, z + 0.45)])
            s.plate(self.d, g, hue(SMOOTH, (214, 182, 168)), 0.42, 0.52, SMOOTH, 3.0)
            for x in (-0.34, 0.34):
                s.plate(self.d, shapely.Point(WIDE + x, z + 1.06).buffer(0.13, quad_segs=4), hue(SMOOTH, (214, 182, 168)), 0.42, 0.56, SMOOTH, 3.0)

    def tower(self, s, a, b, z0, top):
        """A corner tower of rough pink blocks with a cap."""
        m, h = self.m, 0.62
        Z = np.linspace(z0 - 0.9, top + 0.55, int(round((top + 1.45 - z0) / h)) + 1)
        s.box(m, a, b, Z[0], Z[-1], hue(SMOOTH, (138, 110, 102)), 0.3, -0.6, SMOOTH)
        for i, (p, q) in enumerate(zip(Z[:-1], Z[1:])):
            x = (a, a + 1.25, b) if i % 2 else (a, a + 0.85, b)
            for j in range(2):
                s.box(m, x[j] + 0.02, x[j + 1] - 0.02, p + 0.02, q - 0.02, hue(SMOOTH, PINK if (i + j) % 2 else PINK_D), 0.46, 0.25, SMOOTH)
        back = Side(s.b, s.a)
        back.panel(m, SMOOTH, box(s.L - b, top - 0.2, s.L - a, Z[-1]), hue(SMOOTH, (138, 110, 102)), 0.6)
        s.box(m, a - 0.12, b + 0.12, Z[-1], Z[-1] + 0.32, hue(SMOOTH, (206, 176, 162)), 0.62, -0.75, SMOOTH)
        back.panel(m, SMOOTH, box(s.L - b - 0.12, Z[-1], s.L - a + 0.12, Z[-1] + 0.32), hue(SMOOTH, (206, 176, 162)), 0.75)
        c = Polygon([s.uv(a - 0.12, 0.62), s.uv(b + 0.12, 0.62), s.uv(b + 0.12, -0.75), s.uv(a - 0.12, -0.75)])
        m_flat(m, SMOOTH, c, Z[-1] + 0.32, hue(SMOOTH, (206, 176, 162)), 3.0)

    def clock(self, m, d, A, u):
        """The clock that hangs from the crown behind the mouth."""
        z = self.z(u) + CROWN - 1.45
        s = Side((u, 0.55), (u, -0.55))
        g = shapely.Point(0.55, z + 0.5).buffer(0.5, quad_segs=6)
        s.plate(m, g, (60, 62, 64), -0.12, 0.0, METAL)
        s.fill(d, A, "orologio", g, 0.012, "mp_kit_cut")
        m.box(METAL, u - 0.03, u + 0.09, -0.03, 0.03, z + 0.95, z + 1.5, (60, 62, 64))


class PortaleOvest:
    """The gantry on the way out, west of the tunnel: Varese and the lakes to the left, Bioggio to the right."""
    F, N, ZLO, ZHI = FRAME, None, 900.0, 901.0
    U = 84.0

    def outline(self):
        return shapely.box(self.U, -0.1, self.U + 0.2, 0.1)

    def build(self, A, g):
        m, d = self.m, self.d
        z = Tubo.FLOOR[0] + Tubo.FLOOR[1] * self.U + 0.3
        s = Side((self.U, 6.4), (self.U, -6.4))
        c, top = (150, 154, 156), z + 6.7
        for x in (0.0, s.L):
            cz.bx(m, s, x - 0.16, x + 0.16, z - 1.0, top, c, 0.16, -0.16, METAL)
        cz.bx(m, s, 0, s.L, top - 0.24, top, c, 0.12, -0.12, METAL)
        for cell, x in (("s_var", 4.6), ("s_bio", 8.3)):
            cz.plate_sign(m, d, A, s, x, top - 1.75, 2.9, 2.1, cell, 0.18)


# ---------------------------------------------------------------------- pictures
def pictures(A, rng):
    im = Image.new("RGBA", (250, 190), (58, 60, 62, 255))          # a field of white tiles in its dark frame, dirty at the foot
    k = ImageDraw.Draw(im)
    for x in range(8, 242, 26):
        for y in range(8, 182, 25):
            v = int(rng.integers(206, 236) - max(0, y - 120) * 0.45)
            k.rectangle([x, y, min(x + 23, 241), min(y + 22, 181)], fill=(v, v, v - 7))
    A.put("piastrelle", im)
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    k = ImageDraw.Draw(im)
    k.ellipse([2, 2, 157, 157], fill=(244, 244, 238), outline=(40, 42, 44), width=8)
    for i in range(12):
        a = i * np.pi / 6
        k.line([(80 + 54 * np.cos(a), 80 + 54 * np.sin(a)), (80 + 66 * np.cos(a), 80 + 66 * np.sin(a))], fill=(30, 30, 32), width=6)
    k.line([(80, 80), (112, 60)], fill=(30, 30, 32), width=8)
    k.line([(80, 80), (70, 26)], fill=(30, 30, 32), width=5)
    A.put("orologio", im)
    for n, t, kind in (("f_mil", "Milano  Chiasso", "su"), ("f_var", "Varese  P. Tresa", "su"), ("f_aer", "Agno  aeroporto", "su")):
        im = Image.new("RGBA", (340, 64), (0, 80, 158, 255))
        k = ImageDraw.Draw(im)
        k.rounded_rectangle([3, 3, 336, 60], 8, outline=(255, 255, 255), width=3)
        k.text((150, 32), t, font=cz.font(INTER_B, 32), fill=(255, 255, 255), anchor="mm")
        cz.freccia(k, 306, 32, 38, kind, (255, 255, 255))
        A.put(n, im)
    A.put("s_var", cz.cartello_corsia(330, 240, [("t", "Varese"), ("t", "Ponte Tresa"), ("t", "Agno")]))
    A.put("s_bio", cz.cartello_corsia(330, 240, [("t", "Bioggio"), ("t", "Breganzona")]))
    for n, t in (("s_lug", "Lugano centro"), ("s_gan", "Gandria  Cadro")):
        im = Image.new("RGBA", (330, 120), (0, 80, 158, 255))
        k = ImageDraw.Draw(im)
        k.rounded_rectangle([4, 4, 325, 115], 10, outline=(255, 255, 255), width=4)
        k.text((165, 38), t, font=cz.font(INTER_BL, 36), fill=(255, 255, 255), anchor="mm")
        cz.freccia(k, 165, 86, 46, "giu", (255, 255, 255))
        A.put(n, im)


def textures():
    rng = np.random.default_rng(1970)
    A = airolo.Pictures()
    pictures(A, rng)
    A, _ = airolo.pack(A, 1024)
    f = gk.files_of(A, rng)
    f["beton"] = ap.beton(rng)
    return f, A


# ---------------------------------------------------------------------- the old tube
def in_tube(c):
    """Points (.., 3) inside the new tube or its two mouths, whose old banks must go."""
    u, v = FRAME.uv(c)
    h = c[..., 2] - Tubo.FLOOR[0] - Tubo.FLOOR[1] * u
    k = np.clip(abs(v) / HALF, 0, 1)
    return (abs(v) < HALF + 0.05) & (h < SPRING + (CROWN - SPRING) * np.sqrt(1 - k * k) + 0.05) & (u > EAST - 1) & (u < WEST + 1)


def banks(C):
    """Which of the triangles (n, 3, 3) of the old rim reach into the tube: long slivers do with their centre outside it."""
    B = np.array([(i, j, 8 - i - j) for i in range(9) for j in range(9 - i)]) / 8.0
    return in_tube(np.einsum("kc,ncd->nkd", B, C)).any(1)


def clear_walls(root):
    """Drops the faces of the level's walls that reach into the tube (the survey's wall beside the east mouth ran 2 m into it as three strips). -> how many"""
    f, n = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "walls", "items.level.json"), 0
    lines = open(f, encoding="utf-8").read().splitlines() if os.path.exists(f) else []
    for o in (json.loads(ln) for ln in lines if ln.strip()):
        p, pos = os.path.join(root, o.get("shapeName", "").lstrip("/")), np.asarray(o.get("position", (0, 0, 0)), float)
        if not p.endswith(".dae") or not os.path.exists(p) or np.hypot(*(pos[:2] - O)) > 400:
            continue
        with open(p, encoding="utf-8") as h:
            t, q, _ = dr.rewrite_dae(h.read(), pos, banks, corners=True)
        if q:
            with open(p + ".tmp", "w", encoding="utf-8") as h:
                h.write(t)
            os.replace(p + ".tmp", p)
            n += q
    return n


def open_ground(ter):
    """Opens the squares of the ground that stand in the vault behind the two portals (its box had other mouths). Returns how many."""
    k = np.arange(0.0, 1.01, 0.125)
    n = 0
    for a, b in LIDS:
        q = np.array([FRAME.W(u, v, 0)[:2] for u in (a - 3.3, b + 3.3) for v in (-HALF, HALF)])
        (c0, r0), (c1, r1) = (((e - (ter.x0, ter.y0)) // ter.sq).astype(int) for e in (q.min(0), q.max(0)))
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                x, y = np.meshgrid(ter.x0 + (c + k) * ter.sq, ter.y0 + (r + k) * ter.sq)
                P = np.stack([x, y, ter.sample(x, y)], -1)
                u = FRAME.uv(P)[0]
                h = P[..., 2] - Tubo.FLOOR[0] - Tubo.FLOOR[1] * u
                if ter.lay[r, c] != 255 and (in_tube(P) & (h > 0.12) & (u > a - 3.3) & (u < b + 3.3)).any():
                    ter.lay[r, c] = 255
                    n += 1
    return n


def old_tube(root):
    """(rows file, shape, position) of the tube of the step "tunnels" nearest to the middle of ours, None when there is none."""
    f = os.path.join(root, "levels", LEVEL_NAME, "main", "MissionGroup", "tunnels", "items.level.json")
    if not os.path.exists(f):
        return None
    mid, best = O + T * LENGTH / 2, None
    with open(f, encoding="utf-8") as h:
        for ln in h:
            o = json.loads(ln) if ln.strip() else {}
            if o.get("class") == "TSStatic" and o.get("position"):
                q = float(np.hypot(*(np.array(o["position"][:2]) - mid)))
                if q < 12.0 and (best is None or q < best[0]):
                    best = (q, o["shapeName"].lstrip("/"), np.asarray(o["position"], float))
    return best and best[1:]


def strip(text, pos):
    """The shape without its walls, ceiling, lamps and portals; sets the floor. None when it is not the box we know."""
    C = []

    def look(c, mat):
        if mat.startswith("mp_road_asphalt"):
            u, v = FRAME.uv(c)
            C.append(np.c_[u, c[..., 2]][(abs(v) < 5.0) & (u > 4.0) & (u < LENGTH - 4.0)])
        return np.zeros(len(c), bool)
    dr.rewrite_dae(text, pos, look, by_mat=True)
    P = np.concatenate(C) if C else np.zeros((0, 2))
    if len(P) < 4:
        return None
    k, z0 = np.polyfit(P[:, 0], P[:, 1], 1)
    if abs(P[:, 1] - z0 - k * P[:, 0]).max() > 0.35:
        return None
    Tubo.FLOOR = (float(z0), float(k))
    return dr.rewrite_dae(text, pos, lambda c, mat: np.ones(len(c), bool) if mat.startswith(GONE) else banks(c) if mat.startswith("mp_steep_bank") else np.zeros(len(c), bool), by_mat=True, corners=True)


def via_zurigo_tunnel_step(root, report=None):
    """report: a json file for what was done."""
    if not any(zone_steps.here(*b, r=zone_steps.NEAR) for b in zone_steps.PLACES[GROUP]) or os.path.isdir(os.path.join(root, "levels", LEVEL_NAME, "art", "shapes", GROUP)):
        print(f"{GROUP}: not in this level, or there already: nothing done", flush=True)
        return None
    old = old_tube(root)
    zi = bng.LevelFiles(root)
    if old is None or not old[0].endswith(".dae") or old[0] not in zi.NameToInfo:
        print(f"{GROUP}: no tunnel to dress, nothing done", flush=True)
        return None
    r = strip(zi.read(old[0]).decode("utf-8"), old[1])
    if r is None or not r[1]:
        print(f"{GROUP}: another tunnel than expected, nothing done", flush=True)
        return None
    print(f"{GROUP}: {r[1]} old triangles gone, floor {Tubo.FLOOR[0]:.2f} + {Tubo.FLOOR[1]:.4f} u", flush=True)
    path = os.path.join(root, *old[0].split("/"))
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(r[0])
    os.replace(path + ".tmp", path)
    print(f"{GROUP}: {clear_walls(root)} faces of the level's walls taken out of the tube", flush=True)
    ter = tunnels.Terrain(os.path.join(root, "levels", LEVEL_NAME))
    n = open_ground(ter)
    if n:
        ter.save()
    print(f"{GROUP}: {n} squares of the ground opened behind the portals", flush=True)
    return ck.run_step(GROUP, [Tubo, PortaleOvest], textures, root, report, origin_z=330.0, near=0.0, mats=manno_materials)


if __name__ == "__main__":
    via_zurigo_tunnel_step(sys.argv[1])
