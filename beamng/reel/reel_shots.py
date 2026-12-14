"""Shot list of the Instagram reel "Sunset Drive" (2026-12), for magliaso_reel.lua.

Same kinds as beamng/trailer/shots.py (path, orbit, road, still, follow) plus `cockpit` (an AI-driven ETK 800 seen
from the game's driver camera). Frames are 2048 x 1152 (the PC's only screen) (x `ss` supersampling) and are cropped to 9:16 in the edit
(edit_reel.py), so keep the subject in the middle third. Comparison stills sit at the pose of a Mapillary photo of
beamng/verifica/luoghi/ref (point of punti.json minus dist along the bearing; the bearing is from the photo to the
point) and are shown 16:9 in a card.
    python reel_shots.py [--scout] [names...] > magliaso_reel_shots.json
"""
import json, math, sys

# the 0.40 clock on magliaso_pura (clock test of scout 2, 2026-12-13): 0.18-0.19 golden hour, 0.20 sun on the
# mountains, 0.21 first lamps, 0.23 night; 0.81 violet dawn, 0.83 the valley sunlit
GOLDEN, SUNSET, DUSK, LAMPS, AFTERNOON, DAWN, MORNING = 0.178, 0.197, 0.207, 0.213, 0.12, 0.817, 0.92
# core_camera.setFOV is the VERTICAL field of view (scout 2: fov 70 showed about 1.9x the width of a 66 deg phone
# photo; the Lema ridge spanned 53 deg at fov 100): vfov = 2 atan(tan(hfov / 2) * 9 / 16) for a 16:9 frame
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


FIX = {"agno_mly_0": (0.0, 4.0)}   # (forward, left) m, from the scouts (the 8 m of scout 2 made up for a wide fov)


def photo_pose(name):
    pt, d, b, comp, eye = PHOTOS[name]
    x, y = PUNTI[pt]
    r = math.radians(b)
    yaw = (comp + CONV) % 360
    fw, lf = FIX.get(name, (0.0, 0.0))
    h = math.radians(yaw)
    x, y = x - d * math.sin(r) + fw * math.sin(h) - lf * math.cos(h), y - d * math.cos(r) + fw * math.cos(h) + lf * math.sin(h)
    return [round(x, 2), round(y, 2)], round(yaw, 2), eye


def still(name, photo, tod, fov=40.0, pitch=-1.0, fix=None):
    if fix is not None:
        FIX[photo] = fix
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
BEDEA = lv(46.00875278, 8.86314722)        # Monte Lema Panorama (Commons, Dominik Ulmer), above Novaggio
DRONE = lv(45.969692, 8.885114)            # Caslano - Magliaso - Agno (2) (Commons, Beat Ruest), drone
LEMA = lv(46.0408, 8.8361)
YAW_LEMA = round(math.degrees(math.atan2(LEMA[0] - BEDEA[0], LEMA[1] - BEDEA[1])) % 360, 1)
FOLLOW_FOV = 74    # vertical fov: the 9:16 crop keeps all of it in height and ~45 deg across
SHOTS = [
    # --- intro: the photo card and the world opening from it
    still("c01_magliaso", "magliaso_mly_0", AFTERNOON, fov=55, pitch=-2.0),
    dict(rise("b01_magliaso_sale", "magliaso_mly_0", AFTERNOON), fov=85),
    # --- the landscape card: Monte Lema from Bedea at dawn (the photo's alpenglow), and the drone card
    dict(name="c04_lema", kind="still", cam=BEDEA, yaw_deg=YAW_LEMA - 2, eye=2.5, pitch=7.0, fov=40, secs=0.1,
         handle=0.0, tod=DAWN),
    dict(name="c05_drone_caslano", kind="still", cam=[1359.7, -2309.1], yaw_deg=36, eye=75, pitch=-17, fov=52, secs=0.1,
         handle=0.0, tod=MORNING),
    # --- build: cockpit into the low sun (westbound through Magliaso)
    dict(name="k01_cockpit_sole", kind="cockpit", car="etk800", route=[[1450, -897], [1250, -930], [1000, -965]],
         speed=12, secs=5.5, tod=SUNSET, fov=80),
    # --- drop: half-bar cuts (1.2 s each, rendered 3 s)
    dict(name="d01_tornanti_heli", kind="follow", rig="heli_close", car="etk800",
         route=[[700, -1040], [645, -1005], [545, -968], [428, -951]], speed=11, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    dict(name="d02_muro_chase", kind="follow", rig="chase_low", car="etk800",
         route=[[545, -968], [428, -951], [300, -900]], speed=11, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    dict(name="d03_ponte_side", kind="follow", rig="side_high", car="etk800",
         route=[[690, -1080], [767, -1118], [860, -1100]], speed=10, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    dict(name="d04_magliaso_front34", kind="follow", rig="front34", car="etk800",
         route=[[1450, -897], [1250, -930], [1000, -965]], speed=11, secs=3, tod=GOLDEN, fov=75),
    dict(name="d05_paese_road", kind="road", start=[1560, -880], end=[1700, -620], dist=6, skip=0, side=3.0,
         ahead=25, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    dict(name="d06_cantonale_chase", kind="follow", rig="chase_low", car="etk800",
         route=[[-180, -150], [-240, 50], [-300, 250]], speed=12, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    dict(name="d07_caslano_orbit", kind="orbit", centre=CASLANO, dist=[620, 560], az=[255, 245], el=[22, 20],
         fov=80, secs=3, tod=SUNSET),
    dict(name="d08_novaggio_lema", kind="orbit", centre=[-1000, 2000], dist=[520, 460], az=[150, 140],
         el=[14, 12], look_dz=200, fov=80, secs=3, tod=GOLDEN),
    # --- "Strade. Case. Ponti." comparisons
    still("c02_pura_muro", "bus_pura_ronchetti_mly_1", AFTERNOON, fov=70),
    still("c03_agno_case", "agno_mly_0", AFTERNOON, fov=50),
    # --- "Tutto da guidare": cockpit with the lamps on
    dict(name="k02_cockpit_lampioni", kind="cockpit", car="etk800", route=[[1000, -965], [1250, -930], [1450, -897]],
         speed=11, secs=4, tod=LAMPS, fov=80),
    # --- sunset and evening
    dict(name="e01_tramonto_lago", kind="orbit", centre=[900, -1250], dist=[1100, 960], az=[105, 98], el=[9, 11],
         fov=80, secs=5, tod=SUNSET),
    dict(name="e02_magliaso_sera", kind="orbit", centre=[1100, -1000], dist=[320, 460], az=[200, 190], el=[14, 26],
         fov=80, secs=6, tod=DUSK),
    # --- 2026-12-14 michi: no flights over the plain/villages drawn in low detail: road-level shots instead
    dict(name="e03_tramonto_strada", kind="follow", rig="chase_low", car="etk800",
         route=[[1450, -897], [1250, -930], [1000, -965]], speed=11, secs=5, tod=SUNSET, fov=FOLLOW_FOV),
    dict(name="e04_sera_lampioni", kind="follow", rig="front34", car="etk800",
         route=[[1000, -965], [1250, -930], [1450, -897]], speed=10, secs=6, tod=0.215, fov=70),
    dict(name="d09_cantonale_side", kind="follow", rig="side_high", car="etk800",
         route=[[-180, -150], [-240, 50], [-300, 250]], speed=12, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    dict(name="d10_tornanti_front", kind="follow", rig="front34", car="etk800",
         route=[[700, -1040], [645, -1005], [545, -968], [428, -951]], speed=11, secs=3, tod=GOLDEN, fov=70),
    dict(name="d11_ponte_front", kind="follow", rig="front34", car="etk800",
         route=[[690, -1080], [767, -1118], [860, -1100]], speed=10, secs=3, tod=GOLDEN, fov=70),
    dict(name="d12_tornanti_heli_alto", kind="follow", rig="heli", car="etk800",
         route=[[700, -1040], [645, -1005], [545, -968], [428, -951]], speed=11, secs=3, tod=GOLDEN, fov=FOLLOW_FOV),
    # --- 2026-12-14 michi: no car in any shot; free camera only, "simulated" drives in first person (fast on the
    # Cantonale) and cinematics. road kind = the camera at driver's eye height along the AI road, right lane.
    dict(name="r01_tornanti_veloce", kind="road", start=[700, -1040], end=[300, -900], skip=0, dist=110, secs=4, tod=GOLDEN, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
    dict(name="r02_cantonale_pura", kind="road", start=[-180, -150], end=[-300, 250], skip=0, dist=100, secs=3.5, tod=GOLDEN, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
    dict(name="r03_magliaso_sole", kind="road", start=[1450, -897], end=[1000, -965], skip=0, dist=150, secs=5.5, tod=SUNSET, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
    dict(name="r04_sera_lampioni", kind="road", start=[1000, -965], end=[1450, -897], skip=0, dist=140, secs=9, tod=0.215, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
    dict(name="r05_ponte", kind="road", start=[690, -1080], end=[860, -1100], skip=0, dist=90, secs=3, tod=GOLDEN, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
    dict(name="r07_tornanti_drone", kind="road", start=[700, -1040], end=[300, -900], skip=0, dist=120, secs=4, tod=GOLDEN, eye=14, side=0,
         ahead=45, fov=70, look_dz=-6, linear=True),
    dict(name="r09_caslano_cantonale", kind="road", start=CASLANO, end=[767, -1118], skip=0, dist=130, secs=3.5, tod=GOLDEN, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
    dict(name="r10_lago_tramonto", kind="road", start=[767, -1118], end=CASLANO, skip=0, dist=150, secs=5, tod=SUNSET, eye=1.25, side=1.7,
         ahead=22, fov=74, look_dz=0, linear=True),
]
# scout 3: the comparison stills with the vertical fov, the Lema at alpenglow, the drone pose
def _v(name, photo, fov, fix):
    FIX0 = dict(FIX)
    d = still(name, photo, AFTERNOON, fov=fov, fix=fix)
    FIX.clear(); FIX.update(FIX0)
    return d


TODTEST = [_v("t_c01_%d_%d_%d" % (f, a, b), "magliaso_mly_0", f, (a, b)) for f, a, b in
           ((40, 0, 0), (40, 3, 3), (40, 8, 6), (55, 0, 0))] + \
    [_v("t_c02_%d" % f, "bus_pura_ronchetti_mly_1", f, (0, 0)) for f in (40, 55, 70)] + \
    [_v("t_c03_%d" % f, "agno_mly_0", f, (0, 4)) for f in (36, 50)] + \
    [dict(name="t_lema_%03d" % round(t * 1000), kind="still", cam=BEDEA, yaw_deg=YAW_LEMA + 4, eye=2.5, pitch=7.0,
          fov=37, secs=0.1, handle=0.0, tod=t) for t in (0.812, 0.817, 0.822, 0.827)] + \
    [dict(name="t_drone_%d_%d" % (e, y), kind="still", cam=DRONE, yaw_deg=y, eye=e, pitch=-17, fov=52, secs=0.1,
          handle=0.0, tod=MORNING) for e, y in ((75, 45), (60, 40), (90, 40), (75, 52))]
for s in SHOTS:
    s.setdefault("handle", 0.5)


def main(args):
    scout = "--scout" in args
    names = [a for a in args if not a.startswith("--")]
    shots = [s for s in SHOTS if not names or s["name"] in names]
    if scout:
        shots = TODTEST + shots
    json.dump({"scout": scout, "fps": 30, "ss": 1 if scout else 2, "jpg": True, "video": [2048, 1152],
               "preroll": 6, "timescale": 0.25 if scout else 0.02, "shots": shots}, sys.stdout, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
