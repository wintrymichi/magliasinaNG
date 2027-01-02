class_name Surfaces
## Which materials of the zone packs get the fine relief and the weather of shaders/detail.gdshaderinc, and as what kind of
## surface. The pictures are ours, drawn by the Rust tool in godot/texgen. The packs know nothing of it: a material is told
## by its name when its zone's ground is loaded.

enum { ASPHALT, CONCRETE, PLASTER, GRASS, LITTER, GRAVEL, ROCK, SOIL, PAINT, EDGE, WALK,
		WALL, RUBBLE, PIODE, COPPI, TEGOLE, OPENING, PLINTH, CELLS, BRICK, PANEL, SHOP,                   # from WALL on: shaders/house.gdshaderinc
		MASONRY, CAST }                                                                                  # shaders/roadwall.gdshaderinc

## Whole names, or the beginning of one with a * at the end; the first that fits counts. Only things that stand still: the relief
## lies on the map, a thing that moves would swim through it. The hand-made houses (mp_<name>_...) keep their own look, and
## mp_kerb_stone has none: the air holes of the concrete look wrong on granite.
const KINDS := {
	ASPHALT: ["mp_road_asphalt", "mp_far_asphalt", "mp_hard_asphalt", "mp_path_paved", "mp_yard_asphalt", "ter_asphalt"],
	CONCRETE: ["mp_bridge_parapet", "mp_rail_deck", "mp_sidewalk_kerb", "mp_island_kerb", "bld_ashlar", "ter_concrete"],
	PLASTER: ["mp_wall_plaster*"],
	GRASS: ["mp_rb_grass", "ter_grass*", "ter_gardengrass*", "ter_moss"],
	LITTER: ["ter_forestfloor*"],
	GRAVEL: ["mp_road_gravel", "mp_path_gravel", "mp_ballast*", "ter_gravel"],
	ROCK: ["ter_rock", "ter_forestrock"],
	SOIL: ["mp_road_dirt", "mp_path_dirt", "ter_bank*", "ter_mud"],
	PAINT: ["mp_road_paint", "mp_road_paint_yellow"],
	EDGE: ["mp_wear_edge", "mp_wear_gutter"],
	WALK: ["mp_sidewalk", "mp_walk_asphalt", "mp_walk_slab"],
	WALL: ["bld_plaster", "bld_plaster_fine", "bld_plaster_trowel", "bld_plaster_old", "mp_auto_plaster"],
	RUBBLE: ["bld_stone", "bld_stone_dry"],
	PIODE: ["bld_roof_piode", "bld_roof_piode_f"],
	COPPI: ["bld_roof_coppi", "bld_roof_coppi_f"],
	TEGOLE: ["bld_roof_tegole", "bld_roof_tegole_f"],
	OPENING: ["bld_openings", "bld_openings_lit"],
	PLINTH: ["bld_plinth"],
	BRICK: ["bld_brick*"],
	PANEL: ["bld_panel*"],
	SHOP: ["mp_shop_scene"],
	MASONRY: ["mp_wall_stone*"],
	CAST: ["mp_wall_concrete*", "mp_road_wall", "mp_tunnel_portal"],
	CELLS: ["bld_house_atlas", "bld_house_lit", "mp_auto_atlas", "mp_auto_lit"],
}

## The tone of what cars drive on, as a factor (linear) on its picture, whose mean is 0.24. The picture is of old, pale asphalt, and
## a road of it is nearly white in the sun. Here and not in the packs, so that every pack has it. The light wear goes down with the road.
const TONES := {
	"mp_road_asphalt": Vector3(0.325, 0.328, 0.336),                # 0.078, 0.079, 0.081: darker, and the shade on it was nearly black
	"mp_far_asphalt": Vector3(0.325, 0.328, 0.336),
	"mp_road_asphalt_fresh": Vector3(0.165, 0.172, 0.185),
	"mp_hard_asphalt": Vector3(0.60, 0.62, 0.65),
	"mp_path_paved": Vector3(0.60, 0.62, 0.65),
	"ter_asphalt": Vector3(0.45, 0.455, 0.465),
	"mp_road_sett": Vector3(0.66, 0.66, 0.67), "mp_hard_sett": Vector3(0.66, 0.66, 0.67), "mp_path_sett": Vector3(0.66, 0.66, 0.67),
	"mp_road_cobble": Vector3(0.72, 0.72, 0.72), "mp_hard_cobble": Vector3(0.72, 0.72, 0.72), "mp_path_cobble": Vector3(0.72, 0.72, 0.72),
	"mp_wear_blotch": Vector3(0.25, 0.29, 0.35),                    # its light spots are brown
	"mp_wear_age_old": Vector3(0.20, 0.23, 0.28),
	"mp_wear_variation": Vector3(0.28, 0.30, 0.335),
	"mp_wear_frayed": Vector3(0.60, 0.60, 0.60),
}

## Layers of the ground along the roads, on which nothing grows: how much of them is earth and grit.
const VERGES := {"ter_gardengrassverge": 0.20, "ter_grassverge": 0.62, "ter_forestfloorverge": 0.62, "ter_forestfloor2verge": 0.62}


## Walls whose looks the map names: plaster recent, kept or old; kinds of slabs and bricks. Of the others the colour decides.
const AGES := {"mp_road_sett": 7, "mp_hard_sett": 7, "mp_path_sett": 7, "mp_road_cobble": 8, "mp_hard_cobble": 8, "mp_path_cobble": 8,     # laid row by row
		"mp_wear_gutter": 1,                                 # the band along a kerb: wet and dark, no earth (the step walk_slabs of the map)
		"bld_plaster_fine": 2, "bld_plaster_trowel": 3, "bld_plaster_old": 4,
		"bld_panel_gneiss": 1, "bld_panel_travertine": 2, "bld_panel_concrete": 3, "bld_panel_pale": 4, "bld_panel_dark": 5,
		"mp_wall_stone_blocks": 1, "mp_wall_stone_rubble": 2, "mp_wall_stone_dry": 3, "mp_wall_stone_boulders": 4,
		"mp_wall_concrete_boards": 1, "mp_wall_concrete_panels": 2, "mp_wall_concrete_ribs": 3, "mp_wall_concrete_worn": 4,
		"mp_road_wall": 9, "mp_tunnel_portal": 9,                                          # its uv is no length along the wall: laid by the place
		"bld_brick_dark": 1, "bld_brick_red": 2, "bld_brick_orange": 3, "bld_brick_yellow": 4, "bld_brick_white": 5}

## Below the strip of CELLS: what the map itself has as lit. Of the windows HomeLights decides, for all alike.
const LIT := ["bld_house_lit", "mp_auto_lit"]
## Signs, price boards and the ceilings of petrol stations that are lit from inside. Green 0 tells the shader to take the picture's colours.
const SIGNS := ["mp_shop_sign*", "mp_shop_board*", "mp_catene_sign", "mp_osp_sign", "mp_benzinai_atlas", "mp_benzinai_ceiling",
		"mp_distributori_atlas", "mp_distributori_ceiling", "mp_distributori_panel"]
## What burns in the tunnels by day and by night: lamps, guide lights on the kerbs, signs with a light inside.
const BURNS := {"mp_tunnel_fixture": 3.0, "mp_tunnel_lamp": 3.0, "mp_tunnel_guide": 1.6, "mp_tunnel_signs_lit": 0.9}
const SIGN := Color(1.0, 0.0, 0.0)
const LAMP := Color(1.0, 0.507, 0.147)                              # linear


## A picture drawn by the zone itself has a hash at the end of its material's name (mp_x__1a2b3c4d).
static func _plain(material: String) -> String:
	if material.length() > 10 and material[-10] == "_" and material[-9] == "_" and material.right(8).is_valid_hex_number():
		return material.left(-10)
	return material


## Layers that run into each other in the mountains (shaders/mountain.gdshaderinc): bare rock and every kind of meadow.
static func is_alp(layer: String) -> bool:
	return layer in ["Rock", "Gravel", "Moss"] or layer.begins_with("Grass") or layer.begins_with("GardenGrass")


## How much of a layer of the ground lies under trees, by its name: from afar it is as dark as their shade (shaders/terrain.gdshader).
static func under_trees(layer: String) -> float:
	if layer.ends_with("Verge"):
		return 0.85 if layer.begins_with("ForestFloor") else 0.0
	if layer == "ForestRock" or layer.begins_with("BankFall"):
		return 0.95
	if layer == "Bank":
		return 0.85
	return 1.0 if layer.begins_with("ForestFloor") or layer == "BankWood" else 0.0


## -1: none.
static func kind_of(material: String) -> int:
	material = _plain(material)
	for k: int in KINDS:
		for n: String in KINDS[k]:
			if material == n or n.ends_with("*") and material.begins_with(n.left(-1)):
				return k
	return -1


static func shines(material: String) -> bool:
	if material.begins_with("mp_fuel_") and material.get_slice("_", material.get_slice_count("_") - 1) in ["fascia", "ceiling", "totem"]:
		return true
	return SIGNS.any(func(n: String) -> bool: return material == n or n.ends_with("*") and material.begins_with(n.left(-1)))


## The files of the materials of a zone that are not of its ground.
static func files(zone_folder: String) -> PackedStringArray:
	var out := PackedStringArray()
	for f in ResourceLoader.list_directory(zone_folder + "/materials"):
		if f == "table.res" or not f.begins_with("ter_") and (kind_of(f.get_basename()) >= 0 or TONES.has(_plain(f.get_basename())) or AGES.has(_plain(f.get_basename())) or BURNS.has(_plain(f.get_basename())) or HomeWindows.OF.has(_plain(f.get_basename())) or shines(_plain(f.get_basename()))):
			out.append(zone_folder + "/materials/" + f)
	return out


## The table of materials of a zone's packs from BUILDER 15 on (materials/table.res): the kind of surface and the tone of every row.
static func fill(table: ImageTexture) -> void:
	var names: PackedStringArray = table.get_meta("names")
	var nums: PackedFloat32Array = table.get_meta("numbers")
	for i in names.size():
		nums[i * 20 + 11] = kind_of(names[i])
		if kind_of(names[i]) >= WALL and kind_of(names[i]) != CELLS:                     # the game's own pictures, not the pack's
			for k in [8, 9, 10]:
				nums[i * 20 + k] = -1.0
		var plain := _plain(names[i])
		if plain in LIT:
			for k in 3:
				nums[i * 20 + 16 + k] = LAMP[k]
		if shines(plain):
			for k in 3:
				nums[i * 20 + 16 + k] = SIGN[k]
		if TONES.has(plain):
			var t: Vector3 = TONES[plain]
			nums[i * 20] = t.x
			nums[i * 20 + 1] = t.y
			nums[i * 20 + 2] = t.z
		nums[i * 20 + 15] = BURNS.get(plain, 0.0)
		if AGES.has(plain):
			nums[i * 20 + 7] = AGES[plain]
		if HomeLights.atlas_of(plain) > 0:
			nums[i * 20 + 7] = HomeLights.atlas_of(plain)
		if plain == "mp_road_asphalt":
			nums[i * 20 + 7] = 1.0                        # slope_earth
	table.update(Image.create_from_data(5, names.size(), false, Image.FORMAT_RGBAF, nums.to_byte_array()))


## Before anything reads the material. It may come by twice, so nothing here builds on what the material has.
## Zones packed before the step stone_kerbs of the map have the road's asphalt on their pavements: they get the one the step gives.
static func renew(mat: ShaderMaterial, material: String) -> void:
	material = _plain(material)
	if TONES.has(material):
		var t: Vector3 = TONES[material]
		mat.set_shader_parameter("tint", Color(t.x, t.y, t.z).linear_to_srgb())
	if AGES.has(material):
		mat.set_shader_parameter("made", AGES[material])
	if HomeLights.atlas_of(material) > 0:
		mat.set_shader_parameter("made", HomeLights.atlas_of(material))
	if material in LIT:
		mat.set_shader_parameter("glow", LAMP.linear_to_srgb())
	if shines(material):
		mat.set_shader_parameter("glow", SIGN)
	if BURNS.has(material):
		mat.set_shader_parameter("burns", BURNS[material])
	if material == "mp_road_asphalt":
		mat.set_shader_parameter("slope_earth", true)
	if kind_of(material) >= WALL and kind_of(material) != CELLS:                         # the game's own pictures; the pack's need no room on the card then
		for k: String in ["albedo", "normal", "orm"]:
			mat.set_shader_parameter(k + "_tex", null)
		mat.set_shader_parameter("has_normal", false)
		mat.set_shader_parameter("has_orm", false)
	if material != "mp_sidewalk":
		return
	for k: String in ["albedo", "normal", "orm"]:
		mat.set_shader_parameter(k + "_tex", load("res://textures/walk_%s.png" % k))
	mat.set_shader_parameter("tint", Color.WHITE)
	mat.set_shader_parameter("roughness_k", 1.0)
	mat.set_shader_parameter("has_normal", true)
	mat.set_shader_parameter("has_orm", true)
	mat.set_shader_parameter("uv_scale", Vector2.ONE * 4.0 / 6.0)       # there a repeat is 4 m, here 6 m


## On the main thread, before the first zone is loaded.
## Only to measure the shader of many materials: --many=early (the table is read for every corner, as up to build 28) or --many=small
## (one array for all pictures, so they are wrong).
static func _many() -> void:
	var how: String = {"early": "TABLE_IN_VERTEX", "small": "ONE_ARRAY"}.get(Game.option("many"), "")
	if how == "" or _others:
		return
	for k in ["opaque_many", "opaque_many_2s", "scissor_many", "scissor_many_2s", "blend_many", "blend_many_2s"]:
		var path := "res://shaders/world_%s.gdshader" % k
		if ResourceLoader.exists(path):
			var sh := load(path) as Shader
			sh.code = sh.code.replace("#define MANY", "#define MANY\n#define " + how)
			_others.append(sh)
	print("shaders of many materials: ", how, " in ", _others.size())


static var _others: Array[Shader] = []


static func setup() -> void:
	_many()
	RenderingServer.global_shader_parameter_set("surface_tex", _pictures()[0])
	RenderingServer.global_shader_parameter_set("weather_tex", _pictures()[1])
	RenderingServer.global_shader_parameter_set("wall_tex", _pictures()[-2])
	RenderingServer.global_shader_parameter_set("crag_tex", _pictures()[-1])
	RenderingServer.global_shader_parameter_set("windows_at", _pictures()[-3])
	RenderingServer.global_shader_parameter_set("window_of", _pictures()[-4])
	RenderingServer.global_shader_parameter_set("window_rows", _pictures()[-5])
	for i in HOUSES.size():
		RenderingServer.global_shader_parameter_set(HOUSES[i].get_slice(".", 0), _pictures()[2 + i])
	apply()


static func apply() -> void:
	RenderingServer.global_shader_parameter_set("surface_on", float(Graphics.get_option("relief")))


const HOUSES := ["house_colour.jpg", "house_relief.jpg", "openings_colour.png", "openings_relief.png", "cells_colour.png", "cells_relief.png",
		"shop_room.jpg", "shop_front.webp"]

static var _kept: Array = []


static func _pictures() -> Array:
	if _kept.is_empty():
		_kept = [load("res://textures/surfaces.png"), load("res://textures/weather.png")]
		for f: String in HOUSES:
			_kept.append(load("res://textures/" + f))
		var homes := HomeLights.pictures()
		_kept.append_array([homes[1], homes[0], HomeLights.picture()])
		_kept.append(load("res://textures/walls.png"))
		_kept.append(load("res://textures/crag.png"))
	return _kept
