"""Safety of the FINISH chain of build_level.py (2026-12-21): what each finish step needs before it, whether it may
run twice on one level, and the record of the steps a level has had.

- STEPS: for every name in build_level.FINISH, `idempotent` (a second run on a level that has the step leaves the
  level as it is, or makes the same files again) and `after` (the steps it must follow: it reads what they write, or
  its own docstring says so). "*" in `after` means every step of FINISH that does not have "*" itself.
  The table in docs/finish_steps.md explains each entry (what the step reads and writes, where the facts come from).
- check_order(FINISH): an error if a step is missing from STEPS (or STEPS names a step that FINISH does not have), if a
  dependency is not a step, or if FINISH puts a step before one it must follow. build_level.py runs it before the
  first stage, so a wrong order stops a build at once, not after hours.
- The record: levels/<name>/finish_steps.json, inside the level folder, so it goes into the zip too. build_level.py
  starts it when the stages write a new level, and finish() adds a line before and after each step. plan() refuses a
  step that is not idempotent when the record has it already (done, or started and not finished: the level is
  half-changed), or when the level has no record at all (a level built before 2026-12-21, or a released zip: its
  history is unknown; a record started on such a level says so with before_unknown), unless the caller passes
  force. Idempotent steps always run.

Nothing here changes what a step writes: the steps are called as before, and the record is written by finish() after
each step (so a step that rewrites the folder cannot lose it)."""
import json, os, time

REGISTRY = "finish_steps.json"
FORMAT = 1


def step(idempotent, after=()):
    return {"idempotent": bool(idempotent), "after": tuple(after)}


# idempotent: True only where the code (or a lesson in docs/lezioni) shows that a second run makes the same level.
# Everything not shown is False: such a step refuses to run again without --force (docs/finish_steps.md).
STEPS = {
    "optimize": step(False),
    "bare_concrete": step(True),
    "grass": step(True),
    "unpaved": step(False),
    "markings": step(True),
    "road_wear": step(True),
    "yard_wear": step(True, after=["road_wear"]),
    "islands": step(False, after=["markings", "road_wear"]),
    "far_trees": step(True),
    "signs": step(False),
    "paved_edges": step(False, after=["unpaved"]),
    "wall_fill": step(False),
    "wall_doubles": step(False, after=["wall_fill"]),
    "wall_feet": step(False),
    "wall_gaps": step(False, after=["wall_feet"]),
    "understory": step(False),
    "lamps": step(False, after=["islands"]),
    "roadside": step(True, after=["lamps", "islands"]),
    "catenary": step(False),
    "signs_more": step(False, after=["signs", "islands"]),
    "direction_signs": step(True, after=["islands", "signs"]),
    "lake": step(False),
    "house_details": step(False),
    "edifici_veri": step(False, after=["house_details"]),
    "house_extras": step(True, after=["edifici_veri"]),
    "roof_details": step(False, after=["house_details", "house_extras"]),
    "fuel_stations": step(False),
    "roof_posts": step(True, after=["roof_details", "fuel_stations"]),
    "street_life": step(True, after=["roof_posts"]),
    "shopfronts": step(True, after=["street_life", "roof_posts"]),
    "parking": step(True, after=["roof_posts"]),
    "bus_shelters": step(True, after=["islands"]),
    "stop_paint": step(True, after=["markings"]),
    "motorway": step(True, after=["direction_signs"]),
    "sidewalks": step(False, after=["stop_paint", "roadside", "direction_signs"]),
    "roundabouts": step(False, after=["islands", "sidewalks"]),
    "road_seams": step(False, after=["markings", "road_wear", "yard_wear", "islands", "sidewalks", "roundabouts"]),
    "road_humps": step(False, after=["road_seams"]),
    "pavements": step(False, after=["sidewalks", "road_seams", "road_humps"]),
    "edge_bites": step(False, after=["road_seams", "road_humps", "pavements"]),
    "wall_tops": step(True, after=["pavements"]),
    "zebra_photo": step(False, after=["markings", "road_seams", "road_humps", "pavements", "edge_bites"]),
    "dirt_roads": step(False, after=["*", "road_seams", "road_humps", "edge_bites", "one_ground", "verge_grass", "perf_stream"]),
    "straight_lines": step(False, after=["markings", "road_seams", "road_humps", "pavements", "edge_bites", "zebra_photo"]),
    "lines_orto": step(False, after=["markings", "stop_paint", "road_seams", "road_humps", "pavements", "edge_bites", "zebra_photo", "straight_lines"]),
    "steep_skin": step(False),
    "steep_yards": step(False, after=["steep_skin"]),
    "skin_grass": step(False, after=["steep_skin"]),
    "skin_blend": step(True, after=["skin_grass"]),
    "forest_mosaic": step(False, after=["understory"]),
    "forest_grass": step(True, after=["forest_mosaic"]),
    "vineyards_ground": step(False, after=["unpaved", "paved_edges", "steep_skin"]),
    "one_ground": step(True, after=["steep_skin", "steep_yards", "skin_grass", "skin_blend", "skin_rock", "terrain_spikes",
                                    "forest_mosaic", "vineyards_ground", "vanilla_plants", "rock_faces", "via_golf",
                                    "road_humps", "pavements", "edge_bites", "wall_tops"]),
    "bank_ground": step(True, after=["season", "one_ground", "forest_mosaic", "edge_blend"]),
    "ground_colours": step(True, after=["season", "one_ground", "bank_ground", "edge_blend"]),
    "ambient_sounds": step(True),
    "races": step(True, after=["markings", "islands"]),
    "same_textures": step(True, after=["*"]),
    "game_paths": step(True, after=["*", "same_textures"]),
    # Steps that came with the v3.5 merge into main (2026-12-22). Not reviewed one by one yet: every one is treated
    # as not idempotent (the safe default, docs/finish_steps.md). The perf_* chain and the steps round it run on the
    # finished level, after game_paths, in the order of FINISH.
    "bare_paved": step(False),
    "wall_teeth": step(False),
    "wall_textures": step(False),
    "facade_relief": step(False),
    "tall_posts": step(False),
    "skin_rock": step(False),
    "terrain_spikes": step(False),
    "season": step(False),
    "ponte_magliaso": step(False),
    "photo_details": step(False),
    "da_renato": step(False),
    "negozi_magliaso": step(False),
    "distributori_magliaso": step(False),
    "fila_renato": step(False),
    "edifici_mcd": step(False),
    "pura_cantonale": step(False),
    "stazione_ponte_tresa": step(False),
    "tresa_bay": step(False),
    "lungolago_ponte_tresa": step(False),
    "hotel_sole": step(False),
    "caslano_flp": step(False),
    "coop_caslano": step(False),
    "municipio_caslano": step(False),
    "battello": step(False),
    "gardenia_caslano": step(False),
    "stazioni_flp": step(False),
    "golf_club": step(False),
    "raiffeisen_agno": step(False),
    "agno_flp": step(False),
    "neggio_municipio": step(False),
    "novaggio_centro": step(False),
    "ospedale_malcantonese": step(False),
    "breno": step(False),
    "croce_bedigliora": step(True),
    "caslano_giro2": step(False),
    "scuole_paladina_agno": step(False),
    "aranno": step(False),
    "cademario": step(False),
    "bioggio": step(False),
    "curio_bedigliora": step(False),
    "magliasina_caslano": step(False),
    "colomba_tornanti": step(False),
    "salita_bosco": step(False),
    "pura_arrivo": step(False),
    "dogana_ponte_tresa": step(False),
    "negozi_ovest": step(False),
    "negozi_d": step(False),
    "negozi_novaggio": step(False),
    "negozi_c": step(False),
    "negozi_caslano": step(False),
    "benzinai": step(False),
    "ristoranti": step(False),
    "luoghi": step(False, after=["wall_textures", "facade_relief", "house_details", "house_extras", "roof_details"]),
    "lugano": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "far_trees"]),
    "lugano_riva": step(False, after=["lugano", "wall_textures", "roof_details"]),
    "bellinzona_centro": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details"]),
    "castelli_bellinzona": step(False, after=["luoghi", "bellinzona_centro", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details"]),
    "locarno_centro": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details"]),
    "madonna_sasso": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details"]),
    "chiasso": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details"]),
    "mendrisio_centro": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details"]),
    "morcote": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "giornico": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details",
                                   "markings", "road_wear", "photo_details", "far_trees"]),
    "brissago": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "mogno": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "corippo": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "sonogno": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "gurin": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "foroglio": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "ambri": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "gottardo": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "lugano_casino": step(False, after=["lugano_riva"]),
    "licei_lugano": step(False, after=["lugano_riva", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details"]),
    "piazza_dante": step(False, after=["lugano_riva", "wall_textures", "roof_details"]),
    "via_nassa": step(False, after=["lugano_riva", "piazza_dante", "wall_textures", "roof_details"]),
    "pensilina": step(False, after=["lugano", "lugano_riva", "wall_textures", "roof_details"]),
    "lugano_tre": step(False, after=["lugano_riva", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts",
                                     "far_trees"]),
    "ascona": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life",
                                 "far_trees"]),
    "generoso": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "san_salvatore": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "paradiso": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees", "san_salvatore"]),
    "airolo": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "rivera": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "tamaro_linea": step(False, after=["luoghi", "rivera"]),
    "foppa": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees", "tamaro_linea"]),
    "gandria": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "biasca": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "faido": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "riva": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details", "far_trees"]),
    "ospedale_civico": step(False, after=["lugano_tre", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts",
                                          "far_trees"]),
    "stazioni_ticino": step(False, after=["wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts"]),
    "cadenazzo": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "markings", "road_wear",
                                    "islands", "roundabouts", "sidewalks", "signs_more", "direction_signs", "photo_details", "far_trees"]),
    "trevano": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "islands", "sidewalks",
                                  "far_trees"]),
    "icec": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "far_trees"]),
    "liceo_mendrisio": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts"]),
    "mendrisio": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life",
                                    "far_trees"]),
    "diga_verzasca": step(False, after=["markings", "road_wear", "stop_paint", "sidewalks", "rock_faces"]),
    "cinestar": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "islands", "sidewalks",
                                   "far_trees"]),
    "cpt_locarno": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts"]),
    "mcd_locarno": step(False, after=["luoghi", "stazioni_ticino", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life"]),
    "muralto": step(False, after=["luoghi", "wall_textures", "stazioni_ticino", "madonna_sasso", "mcd_locarno", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life"]),
    "via_zurigo": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life"]),
    "lugano_sud": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life"]),
    "aree_a2": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life", "fuel_stations",
                                  "far_trees"]),
    "serfontana": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life", "fuel_stations",
                                     "far_trees", "road_seams", "sidewalks"]),
    "melide": step(False, after=["luoghi", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life", "far_trees", "steep_skin"]),
    "shore": step(True, after=["lake", "lugano", "lugano_riva", "ascona", "morcote", "gandria", "melide", "paradiso", "brissago"]),
    "aeroporto": step(False, after=["luoghi", "melide", "facade_relief", "house_details", "house_extras", "roof_details", "shopfronts", "street_life", "far_trees", "steep_skin"]),
    "manno": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "negozi_d", "street_life", "roof_details", "far_trees", "aeroporto"]),
    "case_auto": step(False, after=["luoghi", "lugano", "lugano_riva", "ascona", "lugano_tre", "ospedale_civico", "pensilina", "piazza_dante", "via_nassa", "licei_lugano", "lugano_casino", "gottardo", "ambri", "giornico", "mogno", "foroglio", "brissago", "gurin", "corippo", "sonogno", "generoso", "foppa", "airolo", "biasca", "faido", "rivera", "bellinzona_centro", "chiasso", "locarno_centro", "morcote", "gandria", "mendrisio_centro", "madonna_sasso", "stazioni_ticino", "cadenazzo", "melide", "aeroporto", "lugano_sud", "mcd_locarno", "muralto", "via_zurigo", "cpt_locarno", "mendrisio", "liceo_mendrisio", "icec", "trevano", "cinestar", "aree_a2", "serfontana", "riva", "manno"]),
    "catene": step(False),
    "cartelloni": step(True),
    "poster_names": step(True),
    "sign_names": step(True, after=["*", "roofs_two_sided", "shopfronts", "catene"]),
    "hand_signs": step(True, after=["*", "roofs_two_sided", "sign_names"]),
    "benzinai_auto": step(False),
    "vanilla_plants": step(False),
    "vanilla_palms": step(False),
    "tall_hedges": step(False),
    "rock_faces": step(False),
    "lavertezzo": step(False, after=["luoghi", "wall_textures", "facade_relief", "house_details", "house_extras", "shopfronts", "street_life", "roof_details",
                                     "markings", "road_wear", "photo_details", "far_trees", "rock_faces"]),
    "opacity_maps": step(False),
    "via_golf": step(False),
    "radars": step(False),
    "pasta_bus": step(True),
    "props_off_road": step(False),
    "ai_graph": step(False),
    "traffic_lights": step(True, after=["markings", "sidewalks", "ai_graph"]),
    "pensilina_lights": step(True, after=["traffic_lights", "pensilina"]),
    "verge_grass": step(False),
    "edge_blend": step(False),
    "road_lips": step(False),
    "tunnels": step(False, after=["steep_skin", "vineyards_ground", "edge_blend", "road_lips"]),
    "airolo_portale": step(False, after=["luoghi", "tunnels"]),
    "passaggi": step(False, after=["stazioni_ticino", "tunnels"]),
    "rampe_lugano": step(True, after=["lugano", "lugano_casino", "tunnels", "passaggi"]),
    "via_zurigo_tunnel": step(False, after=["tunnels"]),
    "deck_notches": step(True, after=["edge_bites", "road_lips", "rampe_lugano"]),
    "edge_lips": step(False, after=["edge_bites", "one_ground"]),
    "madonna_passaggio": step(True, after=["madonna_sasso", "tunnels"]),
    "forest_props": step(False, after=["tunnels", "airolo_portale", "via_zurigo_tunnel"]),
    "lod": step(False),
    "compile_shapes": step(False, after=["*", "game_paths"]),
    "roofs_two_sided": step(False, after=["*", "compile_shapes"]),
    "spawn_previews": step(False, after=["*", "roofs_two_sided"]),
    "perf_clean": step(False, after=["*", "spawn_previews"]),
    "perf_collision": step(False, after=["*", "perf_clean"]),
    "perf_joints": step(False, after=["*", "perf_collision"]),
    "perf_trim": step(False, after=["*", "perf_joints"]),
    "perf_hidden": step(False, after=["*", "perf_trim"]),
    "perf_edges": step(False, after=["*", "perf_hidden"]),
    "perf_models": step(False, after=["*", "perf_edges"]),
    "perf_distance": step(False, after=["*", "perf_models"]),
    "perf_far": step(False, after=["*", "perf_distance"]),
    "perf_textures": step(False, after=["*", "perf_far"]),
    "perf_atlas": step(False, after=["*", "perf_textures"]),
    "perf_settings": step(False, after=["*", "perf_atlas"]),
    "perf_forest": step(False, after=["*", "perf_settings"]),
    "perf_stream": step(False, after=["*", "perf_forest"]),
    "rails_fix": step(True, after=["*", "perf_stream", "road_humps", "pavements", "wall_tops", "one_ground"]),
    "race_ground": step(True, after=["*", "perf_stream", "races", "road_humps", "pavements", "one_ground"]),
    "perf_race": step(False, after=["*", "perf_stream", "race_ground"]),
    "tunnel_passages": step(True, after=["*", "perf_race"]),
    "lane_clear": step(True, after=["*", "tunnel_passages"]),
    "drive_check": step(True, after=["*", "lane_clear"]),
    "citta": step(False, after=["*", "perf_race"]),
    "under_decks": step(True, after=["*", "lane_clear", "citta"]),
    "mouth_ramps": step(True, after=["*", "lane_clear", "under_decks"]),
    "lugano_corsie": step(True, after=["*", "lane_clear", "mouth_ramps"]),
    # "acqua": step(True, after=["*", "perf_race", "citta"]),
    "one_tree": step(True, after=["*", "far_trees", "perf_race"]),
    "trees_off_houses": step(True, after=["*", "perf_race", "citta", "under_decks", "one_tree"]),
    "entrance_signs": step(True, after=["*", "perf_race", "citta"]),
    "house_looks": step(False, after=["*", "perf_race", "citta", "under_decks", "trees_off_houses"]),
    "calm_lines": step(True, after=["*", "perf_race", "citta", "mouth_ramps", "lugano_corsie", "lines_orto", "dirt_roads", "house_looks"]),
    "round_greens": step(True, after=["*", "perf_race", "citta", "dirt_roads", "calm_lines"]),
    "low_tubes": step(True, after=["*", "perf_race", "tunnels", "mouth_ramps", "dirt_roads", "calm_lines"]),
    "clean_ground": step(True, after=["*", "perf_race", "citta", "mouth_ramps", "lugano_corsie", "dirt_roads", "calm_lines", "low_tubes"]),
    "street_ground": step(True, after=["*", "perf_race", "citta", "mouth_ramps", "lugano_corsie", "lines_orto", "dirt_roads", "clean_ground"]),
    "piazze": step(False, after=["*", "perf_race", "citta", "house_looks", "mouth_ramps", "one_tree", "trees_off_houses", "entrance_signs", "dirt_roads", "clean_ground",
                                 "street_ground"]),
    "stone_kerbs": step(True, after=["*", "perf_race", "citta", "mouth_ramps", "lugano_corsie", "lines_orto", "dirt_roads", "clean_ground", "street_ground", "piazze"]),
    "walk_slabs": step(True, after=["*", "perf_race", "citta", "lines_orto", "street_ground", "piazze", "stone_kerbs"]),
    "lawn_kerbs": step(False, after=["*", "perf_race", "citta", "clean_ground", "street_ground", "piazze", "stone_kerbs", "walk_slabs"]),
    "sett_edges": step(True, after=["*", "perf_race", "citta", "lines_orto", "street_ground", "piazze"]),
    "street_order": step(True, after=["*", "perf_race", "citta", "lines_orto", "street_ground", "stone_kerbs", "walk_slabs", "lawn_kerbs"]),
    "shop_pictures": step(True, after=["*", "sign_names", "hand_signs", "perf_race", "citta", "house_looks", "piazze", "stone_kerbs"]),
    "grancia_portale": step(True, after=["*", "tunnels", "perf_race", "calm_lines", "low_tubes", "clean_ground"]),
    "wall_looks": step(True, after=["*", "perf_race", "citta", "lugano_corsie", "calm_lines", "clean_ground", "piazze", "stone_kerbs", "walk_slabs", "lawn_kerbs", "street_order", "grancia_portale"]),
    "road_lamps": step(True, after=["*", "perf_race", "citta", "mouth_ramps", "lugano_corsie", "clean_ground", "piazze", "stone_kerbs", "walk_slabs", "lawn_kerbs", "sett_edges", "street_order"]),
    "shared_edits": step(True, after=["*", "perf_race", "citta", "house_looks", "street_ground", "stone_kerbs", "walk_slabs", "lawn_kerbs", "sett_edges", "street_order", "shop_pictures", "wall_looks", "road_lamps", "mouth_ramps", "one_tree", "trees_off_houses", "entrance_signs", "dirt_roads",
                                      "clean_ground", "piazze"]),
    "zone_names": step(True, after=["*", "perf_race", "citta", "house_looks", "piazze", "entrance_signs", "shared_edits"]),
    "textures_dds": step(True, after=["*", "perf_race", "perf_atlas", "one_tree", "trees_off_houses", "entrance_signs", "dirt_roads", "zone_names"]),
}


class FinishError(Exception):
    """The FINISH chain cannot run as asked (wrong order, a step that must not run again)."""


def check_order(finish, steps=None):
    """Errors (a list of strings, empty when all is well) of the FINISH list [(name, ...)] against STEPS."""
    steps = STEPS if steps is None else steps
    names = [f[0] for f in finish]
    pos = {n: k for k, n in enumerate(names)}
    errs = []
    for n in sorted({n for n in names if names.count(n) > 1}):
        errs.append(f"{n}: twice in FINISH")
    for n in names:
        if n not in steps:
            errs.append(f"{n}: in FINISH but not in finish_guard.STEPS (say whether it is idempotent and what it "
                        "follows, and add its row to docs/finish_steps.md)")
    for n in steps:
        if n not in pos:
            errs.append(f"{n}: in finish_guard.STEPS but not in FINISH")
    star = {n for n in names if "*" in steps.get(n, {}).get("after", ())}
    for n in names:
        for d in steps.get(n, {}).get("after", ()):
            if d == "*":
                for m in names:
                    if m not in star and pos[m] > pos[n]:
                        errs.append(f"{n} must come after every step, but {m} comes after it")
            elif d not in pos:
                errs.append(f"{n}: depends on {d}, which is not a FINISH step")
            elif pos[d] > pos[n]:
                errs.append(f"{n} must come after {d} (FINISH has it before)")
    return errs


def require_order(finish, steps=None):
    errs = check_order(finish, steps)
    if errs:
        raise FinishError("the order of build_level.FINISH breaks a dependency:\n  " + "\n  ".join(errs))


def path(level_dir):
    return os.path.join(level_dir, REGISTRY)


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load(level_dir):
    """The record of the level, or None when it has none (a level made before the record existed)."""
    p = path(level_dir)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        reg = json.load(f)
    if reg.get("format") != FORMAT:
        raise FinishError(f"{p}: unknown format {reg.get('format')!r}")
    return reg


def new(level_name, how, before_unknown=False):
    """A new record. before_unknown: started on a level that had steps before it (no record): a step that is not
    idempotent and not in the history stays refused there without force, as on a level with no record."""
    reg = {"format": FORMAT, "level": level_name, "created": now(), "created_by": how, "history": []}
    if before_unknown:
        reg["before_unknown"] = True
    return reg


def save(level_dir, reg):
    """Written to a new file that then replaces the old one: never into it (a `cp -al` copy of a released level
    shares its files with the original, see CLAUDE.md)."""
    p = path(level_dir)
    tmp = p + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(reg, f, indent=1)
        f.write("\n")
    os.replace(tmp, p)


def state(reg, name):
    """'done', 'started' (began and never finished) or None, from the last line of the step in the record."""
    last = None
    for h in (reg or {}).get("history", ()):
        if h.get("step") == name:
            last = h.get("state")
    return last


def plan(reg, names, force=False, steps=None):
    """Raise FinishError, before anything runs, if one of the steps named (in their order) must not run on this
    level; else the warnings to print (a step run with nothing before it of what it needs)."""
    steps = STEPS if steps is None else steps
    refused, warn = [], []
    for n in names:
        info = steps.get(n, {"idempotent": False, "after": ()})
        if info["idempotent"] or force:
            continue
        if reg is None or (reg.get("before_unknown") and state(reg, n) is None):
            refused.append(f"{n}: not idempotent, and the level has no {REGISTRY} (a level made before "
                           "2026-12-21 or a released zip; or its record began on such a level): nothing says "
                           "whether it has the step already")
        elif state(reg, n) == "done":
            refused.append(f"{n}: not idempotent and the level has it already ({REGISTRY})")
        elif state(reg, n) == "started":
            refused.append(f"{n}: not idempotent and a run of it on this level began and never ended "
                           f"({REGISTRY}): the level may be half-changed")
    if refused:
        raise FinishError("refused (nothing was run):\n  " + "\n  ".join(refused) +
                          "\nRun again with --force only if you know the level does not have these steps "
                          "(docs/finish_steps.md).")
    if reg is not None and not reg.get("before_unknown"):
        for k, n in enumerate(names):
            for d in steps.get(n, {}).get("after", ()):
                if d != "*" and d not in names[:k] and state(reg, d) != "done":
                    warn.append(f"{n} follows {d}, which this level does not have ({REGISTRY})")
    return warn


def mark(reg, name, st, forced=False, seconds=None, note=None):
    line = {"step": name, "state": st, "at": now()}
    if forced:
        line["forced"] = True
    if seconds is not None:
        line["seconds"] = int(round(seconds))
    if note:
        line["note"] = note
    reg["history"].append(line)
