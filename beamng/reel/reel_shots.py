"""Shot list of the Instagram reel "Sunset Drive" (2026-12), for magliaso_reel.lua.

Same kinds as beamng/trailer/shots.py (path, orbit, road, still, follow) plus `cockpit` (an AI-driven ETK 800 seen
from the game's driver camera). Frames are 2048 x 1152 (the PC's only screen) (x `ss` supersampling) and are cropped to 9:16 in the edit
(edit_reel.py), so keep the subject in the middle third. Comparison stills sit at the pose of a Mapillary photo of
beamng/verifica/luoghi/ref (point of punti.json minus dist along the bearing; the bearing is from the photo to the
point) and are shown 16:9 in a card.
    python reel_shots.py [--scout] [names...] > magliaso_reel_shots.json
"""
import json, math, sys

GOLDEN, SUNSET, DUSK, LAMPS, AFTERNOON = 0.24, 0.252, 0.265, 0.29, 0.12
CONV = 1.04        # grid convergence at Magliaso (deg): compass heading -> level grid heading


def lv(lat, lon):
    """WGS84 -> level frame (swisstopo approximate formulas, ~1 m)."""
    p = (lat * 3600 - 169028.66) / 10000
    l = (lon * 3600 - 26782.5) / 10000
    E = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p * p - 44.54 * l ** 3
    N = 1200147.07 + 308807.95 * p + 3745.25 * l * l + 76.63 * p * p - 194.56 * l * l * p + 119.79 * p ** 3
    K = 1.0001374973449562
    return [round((E - 2710830.0) / K, 1), round((N - 1094360.0) / K, 1)]


PUNTI = {"magliaso": (739.02, -1088.97), "agno": (2387.82, 670.47), "bus_pura_ronchetti": (428.0, -951.0),
         "rot_magliaso_est": (1113.5, -969.0), "rot_magliaso_ovest": (767.2, -1118.5)}
PHOTOS = {  # name: (point, dist_m, bearing, compass, eye)
    "magliaso_mly_0": ("magliaso", 17.0, 288, 293.41, 1.6),
    "bus_pura_ronchetti_mly_1": ("bus_pura_ronchetti", 17.4, 157, 136.27, 1.6),
    "agno_mly_0": ("agno", 23.7, 37, 49.07, 1.6),
    "rot_magliaso_est_mly_1": ("rot_magliaso_est", 18.8, 77, 86.34, 1.6),
}


def photo_pose(name):
    pt, d, b, comp, eye = PHOTOS[name]
    x, y = PUNTI[pt]
    r = math.radians(b)
    return [round(x - d * math.sin(r), 2), round(y - d * math.cos(r), 2)], round((comp + CONV) % 360, 2), eye


def still(name, photo, tod, fov=70.0, pitch=-1.0):
    cam, yaw, eye = photo_pose(photo)
    return dict(name=name, kind="still", cam=cam, yaw_deg=yaw, eye=eye, pitch=pitch, fov=fov, secs=0.1,
                handle=0.0, tod=tod, photo=photo)


def rise(name, photo, tod, secs=6.0):
    """From the photo's pose up and forward along its heading (the card opening into the world)."""
    cam, yaw, eye = photo_pose(photo)
    d = (math.sin(math.radians(yaw)), math.cos(math.radians(yaw)))
    P = lambda k, z: [round(cam[0] + d[0] * k, 1), round(cam[1] + d[1] * k, 1), z]
    return dict(name=name, kind="path", fov=70, secs=secs, tod=tod, keys=[
        dict(pos=P(0, eye), look=P(40, eye)), dict(pos=P(25, 18), look=P(160, 0)),
        dict(pos=P(60, 55), look=P(420, 0))])


CASLANO = lv(45.96664, 8.87381)
SHOTS = [
    # --- intro: the photo card and the world opening from it
    still("c01_magliaso", "magliaso_mly_0", AFTERNOON),
    rise("b01_magliaso_sale", "magliaso_mly_0", AFTERNOON),
    # --- build: cockpit into the low sun (westbound through Magliaso)
    dict(name="k01_cockpit_sole", kind="cockpit", car="etk800", route=[[1450, -897], [1250, -930], [1000, -965]],
         speed=12, secs=5.5, tod=SUNSET, fov=65),
    # --- drop: half-bar cuts (1.2 s each, rendered 2.4 s)
    dict(name="d01_tornanti_heli", kind="follow", rig="heli", car="etk800",
         route=[[700, -1040], [645, -1005], [545, -968], [428, -951]], speed=11, secs=3, tod=GOLDEN, fov=60),
    dict(name="d02_muro_chase", kind="follow", rig="chase_low", car="etk800",
         route=[[545, -968], [428, -951], [300, -900]], speed=11, secs=3, tod=GOLDEN, fov=60),
    dict(name="d03_ponte_side", kind="follow", rig="side", car="etk800",
         route=[[690, -1080], [767, -1118], [860, -1100]], speed=10, secs=3, tod=GOLDEN, fov=60),
    dict(name="d04_magliaso_front34", kind="follow", rig="front34", car="etk800",
         route=[[1450, -897], [1250, -930], [1000, -965]], speed=11, secs=3, tod=GOLDEN, fov=50),
    dict(name="d05_paese_road", kind="road", start=[1560, -880], end=[1700, -620], dist=6, skip=0, side=3.0,
         ahead=25, secs=3, tod=GOLDEN, fov=65),
    dict(name="d06_cantonale_chase", kind="follow", rig="chase_low", car="etk800",
         route=[[-180, -150], [-240, 50], [-300, 250]], speed=12, secs=3, tod=GOLDEN, fov=60),
    dict(name="d07_caslano_orbit", kind="orbit", centre=CASLANO, dist=[620, 560], az=[255, 245], el=[22, 20],
         fov=55, secs=3, tod=SUNSET),
    dict(name="d08_novaggio_lema", kind="orbit", centre=[-1000, 2000], dist=[520, 460], az=[150, 140],
         el=[14, 12], look_dz=200, fov=55, secs=3, tod=GOLDEN),
    # --- "Strade. Case. Ponti." comparisons
    still("c02_pura_muro", "bus_pura_ronchetti_mly_1", AFTERNOON),
    still("c03_agno_case", "agno_mly_0", AFTERNOON),
    # --- "Tutto da guidare": cockpit with the lamps on
    dict(name="k02_cockpit_lampioni", kind="cockpit", car="etk800", route=[[1000, -965], [1250, -930], [1450, -897]],
         speed=11, secs=4, tod=LAMPS, fov=65),
    # --- sunset and evening
    dict(name="e01_tramonto_lago", kind="orbit", centre=[900, -1250], dist=[1100, 960], az=[105, 98], el=[9, 11],
         fov=55, secs=5, tod=SUNSET),
    dict(name="e02_magliaso_sera", kind="orbit", centre=[1100, -1000], dist=[320, 460], az=[200, 190], el=[14, 26],
         fov=55, secs=6, tod=LAMPS),
]
for s in SHOTS:
    s.setdefault("handle", 0.5)


def main(args):
    scout = "--scout" in args
    names = [a for a in args if not a.startswith("--")]
    shots = [s for s in SHOTS if not names or s["name"] in names]
    if scout:   # the comparison stills at three fields of view, to measure the game's FOV against the photo
        extra = []
        for s in shots:
            if s["kind"] == "still":
                for f in (55.0, 85.0):
                    extra.append(dict(s, name="%s_fov%d" % (s["name"], f), fov=f))
        shots += extra
    json.dump({"scout": scout, "fps": 30, "ss": 1 if scout else 2, "jpg": True, "video": [2048, 1152],
               "preroll": 6, "timescale": 0.25 if scout else 0.02, "shots": shots}, sys.stdout, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
