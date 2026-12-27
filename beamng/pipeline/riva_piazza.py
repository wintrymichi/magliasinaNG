"""Piazza Grande of Riva San Vitale (step "riva"): the setts of its pavements over the ground of the level, black bollards with white rings, tall
lamps, benches, the panels about the village, the tables of the two cafés. Places from the 10 cm aerial photo and the street photos of
docs/riva_foto.md. Nothing stands on a lane."""
import gottardo_kit as gk
import numpy as np
import shapely
import stazioni_kit as sk
from airolo_kit import box
from faido_case import table
from gottardo_kit import METAL, SMOOTH, hue
from riva_kit import ACCIOTTOLATO, RIVA, Casa, drape, pave
from shapely.geometry import LineString, Polygon
from stazioni_kit import CUT, Side

BLACK, IRON = (38, 38, 40), (46, 48, 50)
# the pavements (level x, y): before the town hall, the inn and the café; before the pink house and into the lane
WEST = [(8097.2, -9419.6), (8094.2, -9425.0), (8088.6, -9433.2), (8083.6, -9439.2), (8080.0, -9443.2), (8076.2, -9443.6), (8076.0, -9451.2), (8070.0, -9452.6), (8066.0, -9456.6), (8060, -9452),
        (8066, -9436), (8078, -9426), (8092, -9415)]
SOUTH = [(8086.9, -9452.4), (8101.0, -9456.3), (8105.4, -9460.0), (8103.6, -9465.0), (8085.5, -9462.0), (8084.4, -9473.5), (8081.2, -9476.0), (8076.6, -9468.5), (8073.0, -9465.8), (8070.6, -9462.6),
         (8072.6, -9458.8), (8077.4, -9454.2), (8086.0, -9456.0)]
ASPHALT = "mp_road_asphalt"                # of the level itself
# where the level's raised pavements stood on the carriageway there is no asphalt under them
GAPS = [[(8096.0, -9418.5), (8097.5, -9414.0), (8097.4, -9413.6), (8097.7, -9412.7), (8099.1, -9413.9), (8097.9, -9417.7), (8097.0, -9419.4)],
        [(8087.8, -9451.2), (8090.7, -9451.8), (8090.8, -9451.9), (8088.2, -9452.8), (8087.5, -9452.5)],
        [(8080.4, -9453.3), (8084.2, -9454.2), (8084.2, -9454.3), (8082.1, -9455.2), (8078.9, -9454.5)],
        [(8062.5, -9460.8), (8070.2, -9452.6), (8073.6, -9451.8), (8062.6, -9460.9)],
        [(8065.9, -9465.5), (8065.8, -9464.8), (8071.9, -9460.1), (8070.6, -9462.5), (8067.0, -9465.0), (8066.2, -9465.8)]]
BOLLARDS = [(WEST[1], WEST[4]), (WEST[5], WEST[6]), (SOUTH[0], SOUTH[1]), (SOUTH[10], SOUTH[11])]
LAMPS = [(8086.9, -9434.6), (8086.6, -9453.6), (8094.6, -9422.6)]

gk.TILE.setdefault(ASPHALT, 4.0)


class Piazza(Casa):
    N = None
    P = [(0, 0), (1, 0), (1, 1), (0, 1)]

    WIDE = True                               # the level's raised pavements go too: they ran out into the square as wedges
    ZLO, ZHI = 270.0, 273.2

    def outline(self):
        houses = shapely.unary_union([Polygon(RIVA.uv(*q.get("wall", q["poly"]))) for q in RIVA.data()["case"].values()])
        near = shapely.unary_union([Polygon(RIVA.uv(*p)).buffer(0) for p in (WEST, SOUTH)]).buffer(3.5)
        return near.difference(houses.buffer(0.3))

    def paved(self):
        houses = shapely.unary_union([Polygon(RIVA.uv(*q.get("wall", q["poly"]))).buffer(-0.05) for q in RIVA.data()["case"].values()])
        return [Polygon(RIVA.uv(*p)).buffer(0).difference(houses) for p in (WEST, SOUTH)]

    def draw(self, m, d, A):
        for g in self.paved():
            pave(m, g, self.g, (158, 156, 150), ACCIOTTOLATO)
        paved = shapely.unary_union(self.paved())
        for p in GAPS:
            drape(m, Polygon(RIVA.uv(*p)).buffer(0.25).difference(paved), self.g, (255, 255, 255), ASPHALT, up=0.055)
        for a, b in BOLLARDS:
            ln = LineString(RIVA.uv(a, b))
            ln = ln.parallel_offset(0.45, "right") if a != WEST[5] else ln.parallel_offset(0.45, "right")
            for t in np.arange(0.6, ln.length, 3.0):
                self.bollard(m, *ln.interpolate(t).coords[0])
        for p in RIVA.uv(*LAMPS):
            self.lamp(m, d, *p)
        for p, e in (((8094.6, -9457.0), (0.96, -0.27)), ((8099.0, -9458.2), (0.96, -0.27)), ((8089.0, -9427.4), (0.56, 0.83))):
            (u, v), = RIVA.uv(p)
            self.bench(m, np.array((u, v)), np.array(e))
        self.panels(m, d, A)
        for p in ((8073.6, -9443.4), (8074.2, -9446.2), (8073.4, -9448.9)):      # the café to the west
            table(m, np.array(RIVA.uv(p)[0]), self.g, (44, 44, 46))
        self.closed(m, d, *RIVA.uv((8074.9, -9450.4))[0])
        for p in ((8078.3, -9461.2), (8081.2, -9463.6)):          # the bar at the mouth of the lane
            u, v = RIVA.uv(p)[0]
            table(m, np.array((u, v)), self.g, (52, 74, 62))
            sk.umbrella(m, u, v, self.g(u, v), 1.45, (64, 140, 104))

    def bench(self, m, p, e):
        """A dark bench without a back: a slab on two feet."""
        z = self.g(*p)
        s = Side(p - 1.1 * e, p + 1.1 * e)
        s.box(m, 0, s.L, z + 0.4, z + 0.47, (62, 60, 60), 0.24, -0.24, METAL)
        for a in (0.25, s.L - 0.45):
            s.box(m, a, a + 0.2, z, z + 0.4, (50, 50, 52), 0.2, -0.2, METAL)

    def bollard(self, m, u, v):
        z = self.g(u, v)
        f = lambda h: m.F.W(u, v, z + h)
        m.tube(METAL, [f(-0.1), f(0.78)], 0.055, BLACK, 8)
        m.tube(METAL, [f(0.78), f(0.86)], 0.058, (226, 226, 222), 8)
        m.tube(METAL, [f(0.86), f(0.94)], 0.055, BLACK, 8)

    def lamp(self, m, d, u, v):
        """A tall black post with a flat round head, a banner of the village on it."""
        z = self.g(u, v)
        f = lambda h: m.F.W(u, v, z + h)
        m.tube(METAL, [f(-0.2), f(0.9)], 0.1, BLACK, 8)
        m.tube(METAL, [f(0.9), f(7.2)], 0.065, BLACK, 8)
        d.tube(METAL, [f(7.2), f(7.32)], 0.36, BLACK, 14)
        d.tube(METAL, [f(7.32), f(7.5)], 0.18, BLACK, 10)
        d.tube(METAL, [f(7.17), f(7.2)], 0.3, (236, 234, 220), 14)

    def panels(self, m, d, A):
        """Three steles that tell about the village and its monuments."""
        for i, p in enumerate(((8088.4, -9454.0), (8089.7, -9454.4), (8091.0, -9454.8))):
            (u, v), = RIVA.uv(p)
            e = np.array([0.96, -0.27]) * 0.45
            z = self.g(u, v)
            s = Side((u + e[0], v + e[1]), (u - e[0], v - e[1]))
            for a in (0.03, s.L - 0.03):
                m.tube(METAL, [m.F.W(*s.uv(a), z - 0.1), m.F.W(*s.uv(a), z + 2.05)], 0.03, BLACK, 6)
            s.box(m, 0.02, s.L - 0.02, z + 0.35, z + 2.0, (150, 150, 148), 0.03, -0.03, METAL)
            for q in (s, Side(s.b, s.a)):
                q.fill(d, A, "stele", box(0.04, z + 0.37, q.L - 0.04, z + 1.98), 0.034, CUT)

    def closed(self, m, d, u, v):
        """A parasol tied up for the evening."""
        z = self.g(u, v)
        f = lambda h: m.F.W(u, v, z + h)
        m.box(SMOOTH, u - 0.35, u + 0.35, v - 0.35, v + 0.35, z, z + 0.12, hue(SMOOTH, (170, 168, 162)), 2.0)
        m.tube(METAL, [f(0.1), f(2.7)], 0.03, (180, 170, 150), 6)
        for a, b, r in ((1.0, 1.5, 0.17), (1.5, 2.1, 0.13), (2.1, 2.6, 0.08)):
            d.tube("mp_kit_tenda", [f(a), f(b)], r, (232, 226, 208), 8)


CASE = [Piazza]
