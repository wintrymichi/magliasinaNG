class_name Surfaces
## Which materials of the zone packs get the fine relief and the weather of shaders/detail.gdshaderinc, and as what kind of
## surface. The pictures are ours, drawn by the Rust tool in godot/texgen. The packs know nothing of it: a material is told
## by its name when its zone's ground is loaded.

enum { ASPHALT, CONCRETE, PLASTER, GRASS, LITTER, GRAVEL, ROCK, SOIL }

## Whole names, or the beginning of one with a * at the end; the first that fits counts. Only things that stand still: the relief
## lies on the map, a thing that moves would swim through it. The hand-made houses (mp_<name>_...) keep their own look, and
## mp_kerb_stone has none: the air holes of the concrete look wrong on granite.
const KINDS := {
	ASPHALT: ["mp_road_asphalt", "mp_far_asphalt", "mp_hard_asphalt", "mp_path_paved", "mp_sidewalk", "mp_walk_asphalt", "mp_yard_asphalt", "ter_asphalt"],
	CONCRETE: ["mp_bridge_parapet", "mp_rail_deck", "mp_sidewalk_kerb", "mp_island_kerb", "bld_plinth", "ter_concrete"],
	PLASTER: ["bld_plaster", "mp_wall_plaster*"],
	GRASS: ["mp_rb_grass", "ter_grass*", "ter_gardengrass*", "ter_moss"],
	LITTER: ["ter_forestfloor*"],
	GRAVEL: ["mp_road_gravel", "mp_path_gravel", "mp_ballast*", "ter_gravel"],
	ROCK: ["ter_rock", "ter_forestrock", "mp_road_wall"],
	SOIL: ["mp_road_dirt", "mp_path_dirt", "ter_bank*", "ter_mud"],
}


## -1: none. A picture drawn by the zone itself has a hash at the end of its material's name (mp_x__1a2b3c4d).
static func kind_of(material: String) -> int:
	if material.length() > 10 and material[-10] == "_" and material[-9] == "_" and material.right(8).is_valid_hex_number():
		material = material.left(-10)
	for k: int in KINDS:
		for n: String in KINDS[k]:
			if material == n or n.ends_with("*") and material.begins_with(n.left(-1)):
				return k
	return -1


## The files of the materials of a zone that are not of its ground.
static func files(zone_folder: String) -> PackedStringArray:
	var out := PackedStringArray()
	for f in ResourceLoader.list_directory(zone_folder + "/materials"):
		if f == "table.res" or not f.begins_with("ter_") and kind_of(f.get_basename()) >= 0:
			out.append(zone_folder + "/materials/" + f)
	return out


## The table of materials of a zone's packs from BUILDER 15 on (materials/table.res): the kind of surface of every row.
static func fill(table: ImageTexture) -> void:
	var names: PackedStringArray = table.get_meta("names")
	var nums: PackedFloat32Array = table.get_meta("numbers")
	for i in names.size():
		nums[i * 20 + 11] = kind_of(names[i])
	table.update(Image.create_from_data(5, names.size(), false, Image.FORMAT_RGBAF, nums.to_byte_array()))


## Zones packed before the step stone_kerbs of the map have the road's asphalt on their pavements: they get the one the step gives.
static func renew(mat: ShaderMaterial, material: String) -> void:
	if material != "mp_sidewalk":
		return
	for k: String in ["albedo", "normal", "orm"]:
		mat.set_shader_parameter(k + "_tex", load("res://textures/walk_%s.png" % k))
	mat.set_shader_parameter("tint", Color.WHITE)
	mat.set_shader_parameter("roughness_k", 1.0)
	mat.set_shader_parameter("has_normal", true)
	mat.set_shader_parameter("has_orm", true)
	mat.set_shader_parameter("uv_scale", Vector2.ONE * 4.0 / 3.0)       # there a repeat is 4 m, here 3 m


## On the main thread, before the first zone is loaded.
static func setup() -> void:
	RenderingServer.global_shader_parameter_set("surface_tex", _pictures()[0])
	RenderingServer.global_shader_parameter_set("weather_tex", _pictures()[1])
	apply()


static func apply() -> void:
	RenderingServer.global_shader_parameter_set("surface_on", float(Graphics.get_option("relief")))


static var _kept: Array = []


static func _pictures() -> Array:
	if _kept.is_empty():
		_kept = [load("res://textures/surfaces.png"), load("res://textures/weather.png")]
	return _kept
