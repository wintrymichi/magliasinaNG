"""The street furniture every level shares: the game's street lamp and wooden pole, the light under a lamp, and the
definitions of the game's street models (materials()). What stands where is decided by the finishing steps (lamps.py,
poles.py, street_life.py, signs_net.py, photo_details.py) and by props_osm.py.
"""
import json, os
import numpy as np
import bng

VANILLA_SHAPES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dati", "vanilla_shape_materials.json")
LIGHT = "/levels/italy/art/shapes/buildings/italy_light_single.dae"
WOODPOLE = "/art/shapes/common/power_lines_procedural/electric_pole_wood_old_01.dae"
# v3.1: the light of a street lamp is a SpotLight aimed down, as the game's Italy level lights its road lamps
# (s_lamp_post_street_single_01: 1500 lm, range 30 m, cone 100/140 deg, ~7 m up; the highway lamps 7500 lm from 12 m).
# Up to v3.0.40 it was a PointLight of 14 m radius: from a head 8.4 m up it lit a pool of a few metres under the lamp
# and left the 30 m between two lamps dark. Ours stand 8.4 m up and 30 m apart. Calibrated in the game (0.40.1,
# 2026-10-21, seven variants from one view above Magliaso): the range and the cone width lit the road between the
# lamps; the lumen changed little (3000 and 6000 looked alike). Range 40 m with a 120/165 deg cone lit it end to end.
LAMP_RANGE = 40.0           # m the cone reaches (the road midway between two lamps is 17 m from each head)
LAMP_INNER, LAMP_OUTER = 120.0, 165.0   # deg, full cone angles
LAMP_LUMEN = 6000.0
LAMP_BRIGHTNESS = LAMP_LUMEN / 5000.0   # the older field: Italy has brightness = lumen / 5000
LAMP_DOWN = [1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 1.0, 0.0]   # the cone's axis (local +Y) turned to -Z, as Italy's


def lamp_light(x, y, z):
    """The light of a street lamp at (x, y, z), under its head: a warm cone aimed at the road, without shadows (about
    2,100 lamps: cheap). nightLight, as the game's own levels have it (core_environment switches every light with it
    on at dusk and off at dawn), so by day the lamps cost nothing."""
    return {"class": "SpotLight", "persistentId": bng.pid(), "position": [float(x), float(y), float(z)],
            "rotationMatrix": LAMP_DOWN, "range": LAMP_RANGE, "innerAngle": LAMP_INNER, "outerAngle": LAMP_OUTER,
            "intensity": LAMP_LUMEN, "intensityUnit": "lm", "brightness": LAMP_BRIGHTNESS,
            "color": [1.0, 0.615, 0.344, 1.0], "useColorTemperature": "true", "colorTemperatureKelvin": "3845",
            "colorTemperatureFilamentId": "blackbody", "colorTemperatureDegradation": "0.000000",
            "castShadows": False, "isEnabled": False, "nightLight": "1"}


def tube(c, z0, z1, r=0.045, n=10):
    a = np.linspace(0, 2 * np.pi, n + 1)
    ring = np.column_stack([np.cos(a), np.sin(a)]) * r + c
    tris = []
    for k in range(n):
        p0, p1 = ring[k], ring[k + 1]
        A, B = np.r_[p0, z0], np.r_[p1, z0]
        Ct, Dt = np.r_[p0, z1], np.r_[p1, z1]
        tris += [A, B, Dt, A, Dt, Ct]
    return np.array(tris)


def box(c, t, w, d, z0, z1):
    nrm = np.array([-t[1], t[0]])
    cs = [c + t * w / 2 + nrm * d / 2, c - t * w / 2 + nrm * d / 2, c - t * w / 2 - nrm * d / 2, c + t * w / 2 - nrm * d / 2]
    tris = []
    for a in range(4):
        p0, p1 = cs[a], cs[(a + 1) % 4]
        tris += [np.r_[p0, z1], np.r_[p0, z0], np.r_[p1, z0], np.r_[p0, z1], np.r_[p1, z0], np.r_[p1, z1]]
    tris += [np.r_[cs[0], z1], np.r_[cs[1], z1], np.r_[cs[2], z1], np.r_[cs[0], z1], np.r_[cs[2], z1], np.r_[cs[3], z1]]
    return np.array(tris)


def materials(level_dir):
    """The definitions of the game's street lamps, benches and delineators, which the finishing steps place: without them
    they were red "missing texture" models (Ticino region, 2026-10-28). Written as art/shapes/props/vanilla.materials.json."""
    with open(VANILLA_SHAPES, encoding="utf-8") as f:
        mats = [v for k, v in json.load(f).items() if not k.startswith("_")]
    bng.write_materials(os.path.join(level_dir, "art", "shapes", "props", "vanilla.materials.json"), mats)
    print("definitions of the game's street models written:", len(mats))
