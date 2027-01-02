"""Which finish steps run where: the Malcantone level (no MAGLIASO_ZONE) and the zones of the Ticino level (config.ZONE).

One pipeline builds both, so a step written for the Malcantone runs in Ticino too unless it is listed here. A new step of
build_level.FINISH needs nothing: it is generic and runs everywhere. Only these need an entry:

ZONE_ONLY   steps for the Ticino zones, not (yet) for the Malcantone, with the reason.
ZONE_SKIP   steps that must not run in a zone, with the reason (usually: the region's streamer or region_base.py does it).
PLACES      steps that build places by hand: the boxes (x0, y0, x1, y1), local metres (the zones and the Malcantone share
            one frame), where they build. A zone runs the step when a box touches its core + NEAR m (area.here); the
            slicer (beamng/ticino/region_slice.py) cuts every zone at its core, so a place on a border is built by both
            zones and drawn once. A step with places in several villages also filters its own list with area.here.

tests/test_zone_steps.py checks that every name here is a finish step and that a step that writes hand-made places is in
PLACES. docs/finish_steps.md, "Ticino zones".
"""
from area import here

NEAR = 100.0

ZONE_ONLY = {
    "tunnels": "tunnels and galleries of the Ticino zones; the Malcantone level v3.5 has none and its look must not change",
    "motorway": "the signs and posts of the motorways; the Malcantone has none",
    "tunnel_passages": "buildings that stand across a road tunnel; the Malcantone has no tunnels",
    "lane_clear": "walls, houses and tubs that stand across a lane, as drive_check finds them; made for the zones' roads",
    "under_decks": "houses under the viaducts of the zones; no bridge of the Malcantone has a house under it",
    "mouth_ramps": "side roads that begin on the deck of a bridge, five places in the zones by hand; none in the Malcantone",
    "lugano_corsie": "four places of Lugano by hand; none in the Malcantone",
    "low_tubes": "railway tunnels under a street or a square with a mound over them; the Malcantone has no tunnels",
    "calm_lines": "walls, pavements and yards of the zones; the look of the Malcantone Nightly is approved as it is",
    "round_greens": "the middles of the roundabouts of the Ticino map; the look of the Malcantone Nightly is approved as it is",
    "clean_ground": "ground through floors and blades before walls, in the zones; the look of the Malcantone Nightly is approved as it is",
    "drive_check": "a report on the roads of a zone; the Malcantone has check_level.py and drive_test.py",
    "citta": "the blocks of the cities in dati/citta.json; the Malcantone has villages and its shapes are streamed",
    "entrance_signs": "the green signs before the motorway entrances; the Malcantone has no motorway",
    "house_looks": "the generated houses outside the Malcantone; those of the Malcantone keep their look (michi, 2026-12-30)",
    "street_ground": "the paint and the yards of the Ticino map; the look of the Malcantone Nightly is approved as it is",
    "piazze": "the squares of OpenStreetMap in the zones; those of the Malcantone keep their look (michi asked for the Ticino map, 2026-12-31)",
    "stone_kerbs": "the pavements of the Ticino map; the look of the Malcantone Nightly is approved as it is",
    "walk_slabs": "the pavements of the Ticino map; the look of the Malcantone Nightly is approved as it is",
    "lawn_kerbs": "the kerbs along the lawns of the towns of the Ticino map; the look of the Malcantone Nightly is approved as it is",
    "sett_edges": "the borders of the setts in the zones; the look of the Malcantone Nightly is approved as it is",
    "street_order": "paint, crossings and fences along the kerb stones of the Ticino map; the Malcantone has none",
    "grancia_portale": "a place of the zone ti_1_m1",
    "wall_looks": "the walls of the Ticino map; the look of the Malcantone Nightly is approved as it is",
    "road_lamps": "the lamps along the main roads of the Ticino map; those of the Malcantone keep their look",
    "shared_edits": "the changes of shared/edits name a zone and a tile of the Ticino level; the Malcantone level has no tiles",
    "zone_names": "materials and textures made per zone get a name of their own, the region merges them by name",
}

ZONE_SKIP = {
    "races": "the time trials and their leaderboards belong to the Malcantone level",
    "race_ground": "the time trials belong to the Malcantone level",
    "pasta_bus": "a vehicle of the Malcantone mod: it would be in the player's mods twice",
    "spawn_previews": "region_base.py names the spawn points of the whole region and moves them onto free lanes",
    "perf_textures": "crops the pictures to what one level uses: the 87 zones share the pictures, a crop per zone would "
                     "load many copies of each",
    "perf_atlas": "as perf_textures: a sheet packed per zone cannot be shared by the zones",
    "perf_forest": "makes pair shapes out of one level's own plants; the region's forest types are one fixed list "
                   "(ticino_plan.json) shared by all zones",
    "perf_stream": "the Malcantone's own streamer; the region's is region_slice.py + ticino/stream.lua",
    "textures_dds": "region_base.py converts the textures of the whole region (textures_dds.convert_level): the zones are "
                    "merged by the names of their pictures",
    "perf_race": "loads the shapes along the time trials (no races, no perf_stream)",
}

PLACES = {
    "ponte_magliaso": [(765, -1103, 805, -1063)],
    "da_renato": [(780, -1070, 821, -1029)],
    "negozi_magliaso": [(1560, -790, 1700, -650)],
    "distributori_magliaso": [(1311, -946, 1704, -634)],
    "fila_renato": [(820, -1070, 890, -1000)],
    "edifici_mcd": [(1600, -800, 1720, -690)],
    "pura_cantonale": [(0, -780, 120, -660)],
    "stazione_ponte_tresa": [(-700, -2490, -610, -2400)],
    "tresa_bay": [(-600, -2480, -510, -2390)],
    "lungolago_ponte_tresa": [(-700, -2650, -620, -2480)],
    "hotel_sole": [(-1070, -2330, -990, -2250)],
    "caslano_flp": [(550, -1630, 650, -1530)],
    "coop_caslano": [(840, -2040, 940, -1940)],
    "municipio_caslano": [(1090, -2350, 1200, -2250)],
    "battello": [(1100, -2450, 1210, -2350)],
    "gardenia_caslano": [(770, -2390, 850, -2310)],
    "stazioni_flp": [(1207, -1092, 1686, -893)],
    "golf_club": [(890, -1150, 990, -1050)],
    "raiffeisen_agno": [(2330, 640, 2430, 740)],
    "agno_flp": [(2400, 470, 2510, 570)],
    "neggio_municipio": [(800, -550, 900, -450)],
    "novaggio_centro": [(-1100, 1960, -1000, 2070)],
    "ospedale_malcantonese": [(-2380, -40, -2270, 70)],
    "breno": [(-170, 4480, -70, 4580)],
    "croce_bedigliora": [(-1830, 1560, -1690, 1830)],
    "caslano_giro2": [(85, -2258, 453, -1625)],
    "scuole_paladina_agno": [(2331, 627, 2331, 627), (211, -826, 211, -826), (712, -1625, 712, -1625)],
    "aranno": [(30, 2790, 110, 2870)],
    "cademario": [(1219, 3287, 1659, 3521)],
    "bioggio": [(3302, 2743, 3428, 2935)],
    "curio_bedigliora": [(-1703, 1114, -487, 1566)],
    "magliasina_caslano": [(700, -1150, 800, -1050)],
    "colomba_tornanti": [(610, -1070, 710, -970)],
    "salita_bosco": [(450, -1020, 550, -920)],
    "pura_arrivo": [(17, -837, 118, -667)],
    "dogana_ponte_tresa": [(-750, -2790, -650, -2690)],
    "negozi_ovest": [(-3883, 818, -3883, 818), (-2904, 1000, -873, 3932)],
    "negozi_d": [(1358, 2591, 4307, 6280)],
    "negozi_novaggio": [(-1092, 1986, -909, 2117)],
    "negozi_c": [(1500, -940, 1580, -880), (2320, 530, 2400, 680)],
    "negozi_caslano": [(383, -2722, 1127, -1147)],
    "benzinai": [(-5930, -1800, 4120, 4650)],
    "ristoranti": [(-5060, -3480, 4190, 6260)],
    "passaggi": [(5946, 1516, 6035, 1725)],
    "rampe_lugano": [(6150, 900, 6215, 935), (5750, 98, 5772, 131), (6670, 1622, 6796, 1674)],
    "deck_notches": [(8904, -12522, 8910, -12513), (13206, -16686, 13210, -16679)],
    "stazioni_ticino": [(5946, 1516, 6035, 1725), (11884, 22770, 12063, 22962), (-5653, 19950, -5453, 20017), (12835, -17586, 13044, -17435),
                        (8688, -13524, 8862, -13351)],
    "via_golf": [(820, -1360, 930, -1250)],
    "lugano": [(6080, 890, 6700, 1510)],
    "lugano_riva": [(6170, 1050, 6770, 1585)],
    "bellinzona_centro": [(11330, 22330, 11600, 22660)],
    "castelli_bellinzona": [(11600, 22310, 11815, 22560), (11980, 22035, 12075, 22105)],
    "locarno_centro": [(-6240, 19440, -5850, 19740)],
    "madonna_sasso": [(-6245, 20255, -6140, 20335), (-5755, 19840, -5705, 19875), (-6300, 20355, -6262, 20386), (-6215, 20299, -6090, 20357), (-6358, 20310, -6346, 20325)],
    "chiasso": [(12800, -17434, 13110, -17280), (13046, -17560, 13430, -17390), (12540, -17300, 12834, -17090), (12895, -16845, 12995, -16775)],
    "mendrisio_centro": [(9400, -13420, 9620, -13000)],
    "morcote": [(3560, -7680, 4060, -7400)],
    "gurin": [(-29930, 35470, -29390, 35920)],
    "brissago": [(-10745, 15280, -10520, 15560), (-10575, 15700, -10500, 15800)],
    "mogno": [(-16790, 48440, -16570, 48800)],
    "corippo": [(-2879, 26977, -2431, 27324)],
    "sonogno": [(-7439, 39451, -6638, 40200)],
    "foroglio": [(-25770, 41670, -25440, 42145)],
    "ambri": [(-14400, 57640, -14205, 57790)],
    "gottardo": [(-24540, 62020, -24020, 62720)],
    "lavertezzo": [(-3190, 29470, -2730, 29850)],
    "lugano_casino": [(6525, 1460, 6800, 1725)],
    "licei_lugano": [(6950, 1495, 7090, 1670), (4965, 2920, 5110, 3080)],
    "piazza_dante": [(6235, 1540, 6375, 1665)],
    "via_nassa": [(6100, 1495, 6165, 1575), (6180, 1055, 6315, 1450)],
    "pensilina": [(6300, 1625, 6535, 1800)],
    "lugano_tre": [(7000, 3510, 7300, 3810), (6740, 2200, 6980, 2350), (7780, 1760, 8050, 1910), (8150, 2000, 8440, 2210),
                   (8910, 2080, 9080, 2320)],
    "ascona": [(-8300, 17680, -7860, 18020)],
    "generoso": [(11640, -6930, 11890, -6765), (11800, -6510, 11840, -6475), (11410, -7058, 11466, -7012)],
    "san_salvatore": [(5890, -130, 5945, -25), (5900, -262, 5945, -172), (5925, -500, 5960, -335), (5935, -880, 6020, -800), (5940, -1605, 6130, -1480)],
    "paradiso": [(5895, -10, 6350, 300), (5930, -215, 6110, -110)],
    "airolo": [(-21240, 59140, -20710, 59440)],
    "biasca": [(6990, 40995, 7335, 41370)],
    "faido": [(-6630, 53840, -6020, 54110)],
    "giornico": [(-535, 45420, -300, 45740)],
    "airolo_portale": [(-21820, 59150, -21440, 59330)],
    "rivera": [(3560, 14960, 3840, 15150)],
    "tamaro_linea": [(1600, 13900, 3650, 15130)],
    "foppa": [(1560, 13915, 1690, 14070)],
    "gandria": [(10170, 1630, 10530, 1900)],
    "ospedale_civico": [(6340, 2970, 6540, 3150)],
    "cadenazzo": [(5010, 17870, 5945, 17992)],
    "trevano": [(7015, 3965, 7290, 4625)],
    "icec": [(10300, 22380, 10900, 22860)],
    "liceo_mendrisio": [(8690, -14312, 8890, -14092)],
    "mendrisio": [(8655, -13045, 8995, -12700)],
    "diga_verzasca": [(-2215, 22495, -1815, 22775)],
    "cinestar": [(7205, 3735, 7305, 3895)],
    "cpt_locarno": [(-6590, 18970, -6280, 19270)],
    "mcd_locarno": [(-5730, 19868, -5676, 19952)],
    "muralto": [(-5735, 19780, -5465, 20130)],
    "via_zurigo": [(5970, 1790, 6780, 2470)],
    "via_zurigo_tunnel": [(5870, 1770, 5990, 1840)],
    "lugano_sud": [(4350, -2325, 4680, -1675)],
    "aree_a2": [(9795, 21270, 9995, 21565), (11680, 24360, 11790, 24515), (8995, -15580, 9145, -15485), (9240, -15600, 9345, -15520)],
    "serfontana": [(11610, -16248, 11860, -15955)],
    "riva": [(7955, -9595, 8195, -9255)],
    "manno": [(3670, 3740, 4275, 5125)],
    "aeroporto": [(2860, 795, 3460, 2185)],
    "melide": [(6290, -4190, 6700, -3985)],
    # the lake fronts of shore_scan.SHORES
    "shore": [(6200, 880, 6800, 1520), (6800, 1250, 7700, 2100), (10050, 1450, 10650, 1950), (6150, -4750, 7000, -3700),
              (3400, -7850, 4200, -7250), (-950, -3050, -250, -2350), (0, -3050, 650, -2350), (950, -3350, 1650, -2050),
              (1700, -2050, 2560, -1000), (2050, -200, 3000, 400), (-8500, 17450, -7650, 18100), (-6000, 18900, -4900, 19950)],
}

# the steps written for one place by hand; the test compares them with PLACES
MULTI = ("scuole_paladina_agno", "negozi_ovest", "negozi_d", "negozi_c", "benzinai", "ristoranti", "stazioni_ticino", "chiasso", "aree_a2")


def _in_malcantone(boxes):
    """area.here says yes to every place in the Malcantone level: whether one of the boxes is really in it."""
    import shapely
    import area
    g = area.malcantone()
    return any(g.distance(shapely.box(*b)) <= NEAR for b in boxes)


def skip(name):
    """None when the finish step runs in this build, else why not."""
    from config import ZONE
    if not ZONE:
        if name in PLACES and not _in_malcantone(PLACES[name]):
            return "a place of the Ticino zones, outside the Malcantone level"
        return "Ticino zones only: " + ZONE_ONLY[name] if name in ZONE_ONLY else None
    if name in ZONE_SKIP:
        return ZONE_SKIP[name]
    if name in PLACES and not any(here(*b, r=NEAR) for b in PLACES[name]):
        return "built by hand in the Malcantone, not in this zone"
    return None
